function AlertaDron()
%ALERTADRON  GUI de alerta de dron por radar pasivo LTE (NI USRP-2901 o simulacion).
%
% Uso:  >> AlertaDron
%   1. Elegir la fuente (Simulacion / USRP-2901 / Archivo .mat) y pulsar Iniciar.
%   2. Con el cielo SIN dron, pulsar Calibrar: mide la linea base y fija el umbral.
%   3. A partir de ahi la app alerta cuando el pico del mapa supera el umbral
%      en M de los ultimos N cuadros.
%
% Cadena por cuadro (ver rp_procesar.m):
%   2 canales -> cancelacion de la senal directa -> mapa distancia-Doppler
%   -> CFAR -> pico -> comparacion con el umbral calibrado.
%
% Requiere MATLAB R2020b o posterior. El modo USRP requiere ademas el
% "Communications Toolbox Support Package for USRP Radio".

p   = rp_parametros();
sim = struct('dron', false, 'eco_dB', -40, 'directa_dB', 40, 'd_torre', 300, 'v', 8);

est.corriendo  = false;
est.calibrando = false;
est.cal        = [];          % resultado de rp_calibrar
est.cal_firma  = [];          % parametros con los que se calibro
est.cal_picos  = [];
est.cal_sumaT  = [];
est.cal_nT     = 0;
est.mascara    = [];
est.hist       = false(1, p.N);
est.alerta     = false;
est.eventos    = cell(0, 5);
est.serie      = nan(1, 300); % historia del pico
est.Tcuadro    = 1;
est.reloj      = tic;
est.usrp       = [];
est.archivo    = [];
est.ultimo     = [];

% ------------------------------------------------------------------ ventana
fig = uifigure('Name', 'Alerta de dron - radar pasivo LTE', 'Position', [60 60 1320 800]);
fig.CloseRequestFcn = @alCerrar;
g0 = uigridlayout(fig, [1 2]);
g0.ColumnWidth = {310, '1x'};

% ---- columna izquierda: controles
gi = uigridlayout(g0, [19 2]);
gi.RowHeight = [repmat({24}, 1, 8), {34, 10, 24, 24, 34, 10, 50, 10, '1x', 30, 30}];
gi.ColumnWidth = {'1x', 110};
gi.RowSpacing = 5;
gi.Padding = [8 8 8 8];

fila = 0;
ddFuente = campo('Fuente de datos', uidropdown(gi, 'Items', {'Simulacion', 'USRP-2901', 'Archivo .mat'}));
efFc   = campo('Frecuencia central (MHz)', uieditfield(gi, 'numeric', 'Value', p.fc/1e6, 'ValueDisplayFormat', '%.2f'));
ddFs   = campo('Muestreo (MHz)', uidropdown(gi, 'Items', {'3.84', '7.68', '15.36'}, 'Value', '7.68'));
efTint = campo('Integracion por cuadro (s)', uieditfield(gi, 'numeric', 'Value', p.Tint, 'Limits', [0.05 1]));
efGan  = campo('Ganancia USRP (dB)', uieditfield(gi, 'numeric', 'Value', p.ganancia, 'Limits', [0 76]));
cbDron = campo('Simulacion: dron presente', uicheckbox(gi, 'Text', '', 'Value', false));
efEco  = campo('Simulacion: eco / ruido (dB)', uieditfield(gi, 'numeric', 'Value', sim.eco_dB, 'Limits', [-70 -10]));
efVel  = campo('Simulacion: velocidad (m/s)', uieditfield(gi, 'numeric', 'Value', sim.v, 'Limits', [0 25]));

fila = fila + 1;
btnIniciar = uibutton(gi, 'Text', 'Iniciar', 'FontWeight', 'bold', 'ButtonPushedFcn', @alIniciar);
btnIniciar.Layout.Row = fila; btnIniciar.Layout.Column = [1 2];

fila = fila + 1;   % separador
efNcal = campo('Cuadros de calibracion', uieditfield(gi, 'numeric', 'Value', 45, 'Limits', [15 2000], 'RoundFractionalValues', 'on'));
efFA   = campo('Falsas detecciones por hora', uieditfield(gi, 'numeric', 'Value', 1, 'Limits', [0.001 1000]));
fila = fila + 1;
btnCal = uibutton(gi, 'Text', 'Calibrar (sin dron en el cielo)', 'ButtonPushedFcn', @alCalibrar);
btnCal.Layout.Row = fila; btnCal.Layout.Column = [1 2];

fila = fila + 2;
gAl = uigridlayout(gi, [1 2]);
gAl.Layout.Row = fila; gAl.Layout.Column = [1 2];
gAl.ColumnWidth = {60, '1x'}; gAl.Padding = [0 0 0 0];
lampara = uilamp(gAl, 'Color', [0.6 0.6 0.6]);
lblEstado = uilabel(gAl, 'Text', 'SIN CALIBRAR', 'FontSize', 20, 'FontWeight', 'bold');

fila = fila + 2;
lblDatos = uilabel(gi, 'Text', 'Detenido.', 'VerticalAlignment', 'top', 'FontName', 'monospaced', 'WordWrap', 'on');
lblDatos.Layout.Row = fila; lblDatos.Layout.Column = [1 2];

fila = fila + 1;
btnLog = uibutton(gi, 'Text', 'Guardar registro de eventos (.csv)', 'ButtonPushedFcn', @alGuardarLog);
btnLog.Layout.Row = fila; btnLog.Layout.Column = [1 2];
fila = fila + 1;
btnCuadro = uibutton(gi, 'Text', 'Guardar ultimo cuadro (.mat)', 'ButtonPushedFcn', @alGuardarCuadro);
btnCuadro.Layout.Row = fila; btnCuadro.Layout.Column = [1 2];

% ---- columna derecha: graficas y registro
gd = uigridlayout(g0, [3 1]);
gd.RowHeight = {'3x', '1.4x', '1.1x'};
gd.Padding = [4 4 4 4];

axMapa = uiaxes(gd);
hImg = imagesc(axMapa, [0 p.dist_max], [-500 500], zeros(2));
axMapa.YDir = 'normal';
axMapa.CLim = [0 25];
try, colormap(axMapa, 'turbo'); catch, colormap(axMapa, 'parula'); end
cb = colorbar(axMapa); cb.Label.String = 'dB sobre el piso de ruido';
hold(axMapa, 'on');
hDet    = plot(axMapa, NaN, NaN, 'wo', 'MarkerSize', 14, 'LineWidth', 2);
hVerdad = plot(axMapa, NaN, NaN, 'w+', 'MarkerSize', 10, 'LineWidth', 1.5);
xlabel(axMapa, 'Distancia biestatica: camino torre-dron-receptor menos camino directo (m)');
ylabel(axMapa, 'Doppler (Hz)');
title(axMapa, 'Mapa distancia-Doppler   (o = pico detectado,  + = posicion real en simulacion)');
axis(axMapa, 'tight');

axSerie = uiaxes(gd);
hSerie = plot(axSerie, 1:numel(est.serie), est.serie, '.-');
hold(axSerie, 'on');
hUmbral = plot(axSerie, [1 numel(est.serie)], [NaN NaN], 'r--', 'LineWidth', 1.5);
ylabel(axSerie, 'Pico / ruido local (dB)');
xlabel(axSerie, 'Cuadros (el mas reciente a la derecha)');
legend(axSerie, {'Pico del mapa', 'Umbral calibrado'}, 'Location', 'northwest');
axSerie.YLim = [5 30];
axSerie.XLim = [1 numel(est.serie)];
grid(axSerie, 'on');

tabla = uitable(gd, 'ColumnName', {'Hora', 'Evento', 'Distancia (m)', 'Doppler (Hz)', 'Nivel (dB)'}, ...
                'Data', est.eventos, 'ColumnWidth', {90, 'auto', 110, 110, 100});

anotar('App abierta', NaN, NaN, NaN);

% =================================================================== funciones
    function h = campo(texto, h)
        fila = fila + 1;
        l = uilabel(gi, 'Text', texto);
        l.Layout.Row = fila; l.Layout.Column = 1;
        h.Layout.Row = fila; h.Layout.Column = 2;
    end

    function alIniciar(~, ~)
        if est.corriendo
            est.corriendo = false;      % el bucle de abajo termina solo
            return
        end
        try
            leerControles();
            abrirFuente();
        catch err
            uialert(fig, err.message, 'No se pudo iniciar');
            return
        end
        firma = [p.fc p.fs p.Tint find(strcmp(ddFuente.Items, ddFuente.Value))];
        if ~isempty(est.cal) && ~isequal(firma, est.cal_firma)
            est.cal = []; est.mascara = [];
            anotar('Parametros cambiados: calibracion anulada', NaN, NaN, NaN);
        end
        est.firma = firma;
        est.corriendo = true;
        est.hist(:) = false;
        btnIniciar.Text = 'Detener';
        habilitar('off');
        anotar(['Inicio: ' ddFuente.Value], NaN, NaN, NaN);

        while est.corriendo && isvalid(fig)
            tc = tic;
            try
                [ref, vig, info] = obtenerCuadro();
                r = rp_procesar(ref, vig, p, est.mascara);
            catch err
                uialert(fig, err.message, 'Error durante la adquisicion o el procesamiento');
                break
            end
            if ~isvalid(fig), return; end
            est.ultimo = struct('ref', ref, 'vig', vig, 'fs', p.fs, 'fc', p.fc);
            decidir(r);
            pintar(r, info);
            drawnow;
            est.Tcuadro = 0.8*est.Tcuadro + 0.2*toc(tc);
        end

        if ~isvalid(fig), return; end
        est.corriendo = false;
        est.calibrando = false;
        cerrarFuente();
        btnIniciar.Text = 'Iniciar';
        btnCal.Text = 'Calibrar (sin dron en el cielo)';
        habilitar('on');
        anotar('Detenido', NaN, NaN, NaN);
    end

    function leerControles()
        p.fc       = efFc.Value * 1e6;
        p.fs       = str2double(ddFs.Value) * 1e6;
        p.Tint     = efTint.Value;
        p.ganancia = efGan.Value;
    end

    function habilitar(v)
        hs = {ddFuente, efFc, ddFs, efTint, efGan};
        for q = 1:numel(hs), hs{q}.Enable = v; end
    end

    function abrirFuente()
        switch ddFuente.Value
            case 'USRP-2901'
                est.usrp = rp_usrp('abrir', p);
            case 'Archivo .mat'
                [f, d] = uigetfile('*.mat', 'Grabacion con variables ref, vig y fs');
                figure(fig);
                if isequal(f, 0), error('No se eligio ningun archivo.'); end
                s = load(fullfile(d, f));
                if ~all(isfield(s, {'ref', 'vig', 'fs'}))
                    error('El archivo debe contener las variables ref, vig y fs.');
                end
                p.fs = s.fs;
                if isfield(s, 'fc'), p.fc = s.fc; end
                est.archivo = struct('ref', s.ref(:), 'vig', s.vig(:), 'pos', 0);
                if numel(est.archivo.ref) < round(p.fs * p.Tint)
                    p.Tint = numel(est.archivo.ref) / p.fs;
                end
        end
    end

    function cerrarFuente()
        try
            if ~isempty(est.usrp), rp_usrp('cerrar', est.usrp); end
        catch
        end
        est.usrp = [];
        est.archivo = [];
    end

    function [ref, vig, info] = obtenerCuadro()
        info = struct('dron', false, 'dist', NaN, 'fd', NaN);
        switch ddFuente.Value
            case 'Simulacion'
                sim.dron   = cbDron.Value;
                sim.eco_dB = efEco.Value;
                sim.v      = efVel.Value;
                [ref, vig, info] = rp_sintetico(p, sim, toc(est.reloj));
            case 'USRP-2901'
                [ref, vig] = rp_usrp('capturar', est.usrp);
            case 'Archivo .mat'
                n = round(p.fs * p.Tint);
                a = est.archivo;
                if a.pos + n > numel(a.ref), a.pos = 0; end
                ref = a.ref(a.pos + (1:n));
                vig = a.vig(a.pos + (1:n));
                est.archivo.pos = a.pos + n;
                pause(0.05);
        end
    end

    % ------------------------------------------------------------ calibracion
    function alCalibrar(~, ~)
        if ~est.corriendo
            uialert(fig, 'Pulsa primero Iniciar y luego Calibrar, con el cielo sin dron.', 'Calibracion');
            return
        end
        est.calibrando = true;
        est.cal = [];
        est.mascara = [];
        est.cal_picos = [];
        est.cal_sumaT = [];
        est.cal_nT = 0;
        est.alerta = false;
        est.hist(:) = false;
        anotar('Calibracion iniciada', NaN, NaN, NaN);
    end

    function calibrar(r)
        % Fase 1 (primer tercio): localizar celdas "sucias" que destacan siempre
        % (interferencias fijas) y enmascararlas. Fase 2: medir la estadistica
        % del pico de ruido y fijar el umbral.
        nTotal = efNcal.Value;
        n1 = ceil(nTotal / 3);
        if est.cal_nT < n1
            if isempty(est.cal_sumaT), est.cal_sumaT = zeros(size(r.T)); end
            est.cal_sumaT = est.cal_sumaT + r.T;
            est.cal_nT = est.cal_nT + 1;
            if est.cal_nT == n1
                est.mascara = (est.cal_sumaT / n1) < 4;     % media > 6 dB = celda sucia
            end
        else
            est.cal_picos(end+1) = r.pico_lin;
        end
        hechos = est.cal_nT + numel(est.cal_picos);
        btnCal.Text = sprintf('Calibrando... %d / %d', hechos, nTotal);
        if hechos >= nTotal
            pfa = min(0.5, efFA.Value * est.Tcuadro / 3600);
            est.cal = rp_calibrar(est.cal_picos, pfa);
            est.cal_firma = est.firma;
            est.calibrando = false;
            btnCal.Text = 'Calibrar (sin dron en el cielo)';
            anotar(sprintf('Calibrado: umbral %.1f dB, %d celdas enmascaradas', ...
                   est.cal.umbral_dB, nnz(~est.mascara)), NaN, NaN, est.cal.umbral_dB);
        end
    end

    % --------------------------------------------------------------- decision
    function decidir(r)
        if est.calibrando
            calibrar(r);
            return
        end
        if isempty(est.cal), return; end
        det = r.pico_lin > est.cal.umbral;
        est.hist = [est.hist(2:end), det];
        ahora = sum(est.hist) >= p.M;
        if ahora && ~est.alerta
            anotar('ALERTA: posible dron', r.pico_dist, r.pico_fd, r.pico_dB);
            beep;
        elseif ~ahora && est.alerta
            anotar('Fin de la alerta', NaN, NaN, NaN);
        end
        est.alerta = ahora;
    end

    % ---------------------------------------------------------------- dibujo
    function pintar(r, info)
        set(hImg, 'XData', r.dist([1 end]), 'YData', r.dop([1 end]), 'CData', r.mapa_dB);
        calibrado = ~isempty(est.cal);
        if calibrado && r.pico_lin > est.cal.umbral
            set(hDet, 'XData', r.pico_dist, 'YData', r.pico_fd);
        else
            set(hDet, 'XData', NaN, 'YData', NaN);
        end
        set(hVerdad, 'XData', info.dist, 'YData', info.fd);

        est.serie = [est.serie(2:end), r.pico_dB];
        hSerie.YData = est.serie;
        if calibrado
            hUmbral.YData = est.cal.umbral_dB * [1 1];
            umbralTxt = sprintf('%.1f dB', est.cal.umbral_dB);
        else
            hUmbral.YData = [NaN NaN];
            umbralTxt = 'sin calibrar';
        end

        if est.calibrando
            lampara.Color = [1 0.8 0]; lblEstado.Text = 'CALIBRANDO'; lblEstado.FontColor = [0.6 0.45 0];
        elseif ~calibrado
            lampara.Color = [0.6 0.6 0.6]; lblEstado.Text = 'SIN CALIBRAR'; lblEstado.FontColor = [0.3 0.3 0.3];
        elseif est.alerta
            lampara.Color = [1 0 0]; lblEstado.Text = 'ALERTA: DRON'; lblEstado.FontColor = [0.85 0 0];
        else
            lampara.Color = [0 0.8 0]; lblEstado.Text = 'DESPEJADO'; lblEstado.FontColor = [0 0.5 0];
        end

        txt = sprintf(['Cancelacion directa: %5.1f dB\n' ...
                       'Residuo (ruido):     %5.1f dBFS\n' ...
                       'Pico: %4.1f dB  %4.0f m  %+4.0f Hz\n' ...
                       'Umbral: %s\n' ...
                       'Micro-Doppler: %4.1f dB  Cuadro: %.2f s'], ...
                      r.canc_dB, r.pot_res_dBFS, r.pico_dB, r.pico_dist, r.pico_fd, ...
                      umbralTxt, r.micro_dB, est.Tcuadro);
        if r.saturacion > 1e-4
            txt = sprintf('%s\nSATURACION %.2f %%: baja la ganancia', txt, 100*r.saturacion);
        end
        lblDatos.Text = txt;
    end

    % --------------------------------------------------------------- registro
    function anotar(evento, dist, fd, nivel)
        est.eventos = [{datestr(now, 'HH:MM:SS'), evento, num(dist, '%.0f'), ...
                        num(fd, '%+.0f'), num(nivel, '%.1f')}; est.eventos];
        if isvalid(tabla), tabla.Data = est.eventos; end
    end

    function s = num(x, fmt)
        if isnan(x), s = ''; else, s = sprintf(fmt, x); end
    end

    function alGuardarLog(~, ~)
        [f, d] = uiputfile('*.csv', 'Guardar registro', ['eventos_' datestr(now, 'yyyymmdd_HHMMSS') '.csv']);
        figure(fig);
        if isequal(f, 0), return; end
        writecell([{'Hora', 'Evento', 'Distancia_m', 'Doppler_Hz', 'Nivel_dB'}; flipud(est.eventos)], fullfile(d, f));
    end

    function alGuardarCuadro(~, ~)
        if isempty(est.ultimo)
            uialert(fig, 'Todavia no hay ningun cuadro capturado.', 'Guardar cuadro');
            return
        end
        [f, d] = uiputfile('*.mat', 'Guardar cuadro', ['cuadro_' datestr(now, 'yyyymmdd_HHMMSS') '.mat']);
        figure(fig);
        if isequal(f, 0), return; end
        s = est.ultimo; %#ok<NASGU>
        save(fullfile(d, f), '-struct', 's');
    end

    function alCerrar(~, ~)
        est.corriendo = false;
        cerrarFuente();
        delete(fig);
    end
end
