"""Panel "Asistente Claude" para la app de alerta de dron.

Conversa con Claude Code (el programa `claude` de la terminal) sin salir de la
app. Usa la cuenta con la que ya iniciaste sesion en Claude Code: no hace falta
clave de API. Claude trabaja en la carpeta del proyecto y lee CLAUDE.md, donde
esta resumido todo el contexto (antenas, pruebas de campo, decisiones).

Cada mensaje lanza `claude -p ... --output-format stream-json --resume <id>`,
asi la conversacion continua entre mensajes. Ademas se le pasa el estado
actual del radar (ultimo cuadro, alerta, umbral) para que pueda explicar lo
que se ve en pantalla.

Tambien hay un boton para abrir Claude Code completo en una terminal aparte.
"""
import json
import os
import shutil
import subprocess

from PySide6 import QtCore, QtGui, QtWidgets

ATAJOS = [
    ('Explica la pantalla', 'Explicame en palabras simples lo que muestra ahora la app del radar '
                            '(mapa, espectrograma Doppler-tiempo y estado) y si hay algo en movimiento.'),
    ('¿Por qué no detecta?', 'Con el estado actual del radar, ¿que puede estar impidiendo detectar el dron? '
                             'Dame 3 cosas concretas para revisar en campo, de la mas a la menos probable.'),
    ('Resumen para el reporte', 'Escribe un resumen breve (5-8 lineas) de los avances del proyecto y de lo que '
                                'muestra esta sesion del radar, para presentarlo en la reunion.'),
]

PERMISOS_LECTURA = ['Read', 'Grep', 'Glob', 'LS']
PERMISOS_ANALISIS = PERMISOS_LECTURA + ['Bash(python:*)', 'Bash(ls:*)', 'Bash(conda run:*)', 'Write', 'Edit']


def buscar_claude():
    """Ruta del ejecutable `claude` o None."""
    ruta = shutil.which('claude')
    if ruta:
        return ruta
    for cand in ('~/.local/bin/claude', '~/.claude/local/claude', '~/.npm-global/bin/claude',
                 '/usr/local/bin/claude'):
        cand = os.path.expanduser(cand)
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return None


def entorno_limpio():
    """Variables de entorno sin las de una sesion de Claude Code que abrio la app
    (si no, `claude` cree que corre anidado dentro de otra sesion)."""
    env = QtCore.QProcessEnvironment.systemEnvironment()
    for k in env.keys():
        if k == 'CLAUDECODE' or k.startswith('CLAUDE_CODE_'):
            env.remove(k)
    return env


def carpeta_proyecto():
    """Carpeta raiz del proyecto: la primera, subiendo desde esta, que tenga CLAUDE.md."""
    if os.environ.get('RADAR_PROYECTO'):
        return os.path.expanduser(os.environ['RADAR_PROYECTO'])
    d = os.path.dirname(os.path.abspath(__file__))
    for _ in range(4):
        if os.path.isfile(os.path.join(d, 'CLAUDE.md')):
            return d
        d = os.path.dirname(d)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class PanelClaude(QtWidgets.QWidget):
    def __init__(self, contexto=None, parent=None):
        """contexto: funcion sin argumentos que devuelve el estado del radar (texto)."""
        super().__init__(parent)
        self.contexto = contexto or (lambda: '')
        self.exe = buscar_claude()
        self.cwd = carpeta_proyecto()
        self.sesion = None
        self.proc = None
        self.buf = b''
        self.respuesta = ''
        self.html_previo = ''
        self._construir()
        if self.exe:
            self._estado(f'Listo. Carpeta: {self.cwd}')
        else:
            self._estado('No encuentro el programa "claude". Instala Claude Code y reinicia la app.', error=True)

    # ------------------------------------------------------------ interfaz
    def _construir(self):
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        cab = QtWidgets.QHBoxLayout()
        t = QtWidgets.QLabel('Asistente Claude')
        t.setStyleSheet('font-size: 16px; font-weight: bold; color: #e8a87c;')
        cab.addWidget(t)
        cab.addStretch(1)
        b = QtWidgets.QToolButton()
        b.setText('Nueva')
        b.setToolTip('Empieza una conversacion nueva')
        b.clicked.connect(self.nueva)
        cab.addWidget(b)
        b = QtWidgets.QToolButton()
        b.setText('Terminal')
        b.setToolTip('Abre Claude Code completo en una terminal, en la carpeta del proyecto')
        b.clicked.connect(self.abrir_terminal)
        cab.addWidget(b)
        lay.addLayout(cab)

        self.chat = QtWidgets.QTextBrowser()
        self.chat.setOpenExternalLinks(True)
        self.chat.setStyleSheet('QTextBrowser { background: #14171c; border: 1px solid #2b3038; '
                                'border-radius: 6px; padding: 6px; font-size: 13px; }')
        lay.addWidget(self.chat, 1)

        at = QtWidgets.QHBoxLayout()
        for nombre, texto in ATAJOS:
            b = QtWidgets.QPushButton(nombre)
            b.setStyleSheet('font-size: 11px; padding: 3px 6px;')
            b.clicked.connect(lambda _=False, t=texto: self.enviar(t))
            at.addWidget(b)
        lay.addLayout(at)

        fila = QtWidgets.QHBoxLayout()
        self.entrada = QtWidgets.QPlainTextEdit()
        self.entrada.setPlaceholderText('Escribe a Claude... (Ctrl+Enter para enviar)')
        self.entrada.setFixedHeight(64)
        fila.addWidget(self.entrada, 1)
        self.btEnviar = QtWidgets.QPushButton('Enviar')
        self.btEnviar.setFixedHeight(64)
        self.btEnviar.clicked.connect(lambda: self.enviar(self.entrada.toPlainText()))
        fila.addWidget(self.btEnviar)
        lay.addLayout(fila)
        QtGui.QShortcut(QtGui.QKeySequence('Ctrl+Return'), self.entrada,
                        activated=lambda: self.enviar(self.entrada.toPlainText()))

        pie = QtWidgets.QHBoxLayout()
        self.chAnalisis = QtWidgets.QCheckBox('Permitir que ejecute Python y edite archivos')
        self.chAnalisis.setToolTip('Sin marcar, Claude solo puede leer archivos del proyecto.')
        pie.addWidget(self.chAnalisis)
        pie.addStretch(1)
        lay.addLayout(pie)
        self.lbEstado = QtWidgets.QLabel()
        self.lbEstado.setWordWrap(True)
        lay.addWidget(self.lbEstado)

        self._agregar('claude', 'Hola. Conozco el proyecto del radar pasivo (CLAUDE.md) y veo el estado del '
                                'radar en vivo. Preguntame lo que necesites, o usa los botones de abajo.')

    def _estado(self, texto, error=False):
        self.lbEstado.setText(texto)
        self.lbEstado.setStyleSheet('font-size: 11px; color: %s;' % ('#ff6b6b' if error else '#8b949e'))

    def _bloque(self, quien, texto_md):
        if quien == 'herramienta':
            import html
            return f'<p style="color:#8b949e;font-size:11px;margin:2px 0;">⚙ {html.escape(texto_md)}</p>'
        doc = QtGui.QTextDocument()
        doc.setMarkdown(texto_md)
        cuerpo = doc.toHtml()
        cuerpo = cuerpo[cuerpo.find('<body'):]
        cuerpo = cuerpo[cuerpo.find('>') + 1:cuerpo.rfind('</body>')]
        if quien == 'tu':
            return ('<div style="margin:6px 0;"><span style="color:#7cc4ff;font-weight:bold;">Tú</span>'
                    f'<div style="color:#dbe7f3;">{cuerpo}</div></div>')
        if quien == 'herramienta':
            return f'<div style="color:#8b949e;font-size:11px;margin:2px 0;">⚙ {cuerpo}</div>'
        return ('<div style="margin:6px 0;"><span style="color:#e8a87c;font-weight:bold;">Claude</span>'
                f'<div style="color:#e6e6e6;">{cuerpo}</div></div>')

    def _agregar(self, quien, texto):
        self.html_previo += self._bloque(quien, texto)
        self._mostrar()

    def _mostrar(self, extra=''):
        self.chat.setHtml(self.html_previo + extra)
        sb = self.chat.verticalScrollBar()
        sb.setValue(sb.maximum())

    # ------------------------------------------------------------ acciones
    def nueva(self):
        if self.proc is not None:
            self.proc.kill()
        self.sesion = None
        self.html_previo = ''
        self._agregar('claude', 'Conversacion nueva. ¿En que te ayudo?')

    def abrir_terminal(self):
        if not self.exe:
            QtWidgets.QMessageBox.warning(self, 'Claude', 'No encuentro el programa "claude".')
            return
        args = [self.exe] + (['--resume', self.sesion] if self.sesion else [])
        for term, pre in (('alacritty', ['--working-directory', self.cwd, '-e']), ('gnome-terminal', ['--']), ('konsole', ['-e']), ('xfce4-terminal', ['-x']),
                          ('x-terminal-emulator', ['-e']), ('xterm', ['-e'])):
            if shutil.which(term):
                env = {k: v for k, v in os.environ.items()
                       if k != 'CLAUDECODE' and not k.startswith('CLAUDE_CODE_')}
                subprocess.Popen([term] + pre + args, cwd=self.cwd, env=env, start_new_session=True)
                self._estado(f'Claude Code abierto en {term}.')
                return
        QtWidgets.QMessageBox.warning(self, 'Claude', 'No encontre ninguna terminal para abrir Claude Code.')

    def enviar(self, texto):
        texto = texto.strip()
        if not texto:
            return
        if self.proc is not None:
            self._estado('Espera a que Claude termine la respuesta anterior.')
            return
        if not self.exe:
            self._estado('No encuentro el programa "claude".', error=True)
            return
        self.entrada.clear()
        self._agregar('tu', texto)
        estado = self.contexto()
        sistema = ('Estas integrado como asistente en la app de alerta de dron (radar pasivo LTE) de este '
                   'proyecto. El usuario es ingeniero fisico, no de telecomunicaciones: explica desde la fisica, '
                   'en espanol, breve y claro. Respuestas cortas (se leen en un panel lateral).')
        if estado:
            sistema += '\n\nESTADO ACTUAL DEL RADAR (en vivo, desde la app):\n' + estado
        permisos = PERMISOS_ANALISIS if self.chAnalisis.isChecked() else PERMISOS_LECTURA
        args = ['-p', texto, '--output-format', 'stream-json', '--verbose', '--include-partial-messages',
                '--append-system-prompt', sistema, '--allowedTools', ','.join(permisos)]
        if self.sesion:
            args += ['--resume', self.sesion]
        self.proc = QtCore.QProcess(self)
        self.proc.setWorkingDirectory(self.cwd)
        self.proc.setProcessEnvironment(entorno_limpio())
        self.proc.setProcessChannelMode(QtCore.QProcess.SeparateChannels)
        self.proc.readyReadStandardOutput.connect(self._leer)
        self.proc.finished.connect(self._terminado)
        self.buf, self.respuesta = b'', ''
        self.btEnviar.setEnabled(False)
        self._estado('Claude esta pensando...')
        self._mostrar(self._bloque('claude', '_pensando..._'))
        self.proc.start(self.exe, args)

    def _leer(self):
        self.buf += bytes(self.proc.readAllStandardOutput())
        *lineas, self.buf = self.buf.split(b'\n')
        cambio = False
        for ln in lineas:
            try:
                ev = json.loads(ln)
            except ValueError:
                continue
            tipo = ev.get('type')
            if ev.get('session_id'):
                self.sesion = ev['session_id']
            if tipo == 'stream_event':
                e = ev.get('event', {})
                if e.get('type') == 'content_block_delta' and e.get('delta', {}).get('type') == 'text_delta':
                    self.respuesta += e['delta'].get('text', '')
                    cambio = True
            elif tipo == 'assistant':
                for c in ev.get('message', {}).get('content', []):
                    if c.get('type') == 'tool_use':
                        if self.respuesta.strip():
                            self._agregar('claude', self.respuesta)
                            self.respuesta = ''
                        self._agregar('herramienta', self._describir_herramienta(c))
                        cambio = True
                    elif c.get('type') == 'text' and not self.respuesta:
                        # sin mensajes parciales (version vieja de claude): llega el texto completo
                        self.respuesta = c.get('text', '')
                        cambio = True
            elif tipo == 'result':
                if ev.get('is_error'):
                    self._estado('Claude devolvio un error: ' + str(ev.get('result', ''))[:200], error=True)
                elif not self.respuesta and not self.html_previo.endswith('</div></div>') and ev.get('result'):
                    self.respuesta = ev['result']
        if cambio:
            self._mostrar(self._bloque('claude', self.respuesta or '_pensando..._'))

    @staticmethod
    def _describir_herramienta(c):
        n, i = c.get('name', ''), c.get('input', {}) or {}
        det = i.get('file_path') or i.get('pattern') or i.get('command') or i.get('path') or ''
        det = str(det)
        if len(det) > 70:
            det = '…' + det[-70:]
        return f'{n}  {det}'

    def _terminado(self, codigo, _estado):
        err = bytes(self.proc.readAllStandardError()).decode('utf-8', 'replace').strip()
        if self.respuesta.strip():
            self._agregar('claude', self.respuesta)
        else:
            self._mostrar()
        if codigo != 0 and not self.respuesta.strip():
            msg = err.splitlines()[-1] if err else f'codigo {codigo}'
            if 'login' in err.lower() or 'auth' in err.lower():
                msg += '  (abre "Terminal" e inicia sesion en Claude Code)'
            self._estado('No se pudo hablar con Claude: ' + msg, error=True)
        else:
            self._estado('Listo.' + ('  (conversacion guardada)' if self.sesion else ''))
        self.respuesta = ''
        self.proc.deleteLater()
        self.proc = None
        self.btEnviar.setEnabled(True)
