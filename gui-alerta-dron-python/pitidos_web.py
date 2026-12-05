"""Servidor de pitidos para el celular. Abre http://IP_DEL_PC:8000 en el celular (misma red),
toca 'Activar sonido' y deja la pantalla encendida. campo.py escribe cada pitido en EVENTOS."""
import http.server, json, os, tempfile
EVENTOS = os.path.join(tempfile.gettempdir(), 'campo_eventos.json')
PAGINA = """<!doctype html><html><head><meta name=viewport content="width=device-width,initial-scale=1">
<style>body{font-family:sans-serif;text-align:center;font-size:7vw;margin-top:20vh}
button{font-size:7vw;padding:4vw}#e{font-size:12vw;margin-top:8vw}</style></head><body>
<button id=b>Activar sonido</button><div id=e>-</div><script>
let ctx,ult=null;const T={inicio:['CORRE / VUELA',[[1500,.18],[0,.12],[1500,.18],[0,.12],[1500,.18]]],
fin:['PARA',[[500,1.0]]],corto:['QUIETO (grabando)',[[700,.25]]],doble:['TERMINO',[[700,.25],[0,.15],[700,.25]]]};
function tono(seq){let t=ctx.currentTime;for(const [f,d] of seq){if(f){const o=ctx.createOscillator(),g=ctx.createGain();
o.frequency.value=f;g.gain.value=.9;o.connect(g);g.connect(ctx.destination);o.start(t);o.stop(t+d);}t+=d;}}
b.onclick=()=>{ctx=new AudioContext();tono([[700,.1]]);b.textContent='Sonido activo';
if(navigator.wakeLock)navigator.wakeLock.request('screen').catch(()=>{});
setInterval(async()=>{try{const r=await (await fetch('/e?'+Date.now())).json();
if(ult===null){ult=r.id;return}if(r.id!==ult){ult=r.id;const x=T[r.tipo];e.textContent=x[0];tono(x[1]);
if(navigator.vibrate)navigator.vibrate(r.tipo=='fin'?800:[200,100,200]);}}catch(_){}} ,200)};
</script></body></html>"""
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/e'):
            try: d = open(EVENTOS).read()
            except OSError: d = '{"id":0,"tipo":"-"}'
            b = d.encode(); ct = 'application/json'
        else:
            b = PAGINA.encode(); ct = 'text/html'
        self.send_response(200); self.send_header('Content-Type', ct); self.send_header('Cache-Control', 'no-store')
        self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
if __name__ == '__main__':
    http.server.ThreadingHTTPServer(('0.0.0.0', 8000), H).serve_forever()
