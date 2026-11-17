function varargout = rp_usrp(accion, varargin)
%RP_USRP  Acceso al NI USRP-2901 (en MATLAB se llama plataforma 'B210').
%
%   h = rp_usrp('abrir', p)             abre el radio con los parametros p
%   [ref, vig] = rp_usrp('capturar', h) captura un cuadro de p.Tint segundos
%   rp_usrp('cerrar', h)
%
% Requiere "Communications Toolbox Support Package for USRP Radio".
% Conexion: RF A (RX2) = antena de REFERENCIA (hacia la torre)
%           RF B (RX2) = antena de VIGILANCIA (hacia el cielo)
% Los dos canales comparten oscilador y reloj dentro del equipo, por eso son
% coherentes (condicion indispensable del radar pasivo).
%
% AVISO: esta parte NO se ha podido probar sin el equipo. Es lo primero que
% hay que verificar cuando llegue el USRP.

switch accion
    case 'abrir'
        p = varargin{1};
        if isempty(which('comm.SDRuReceiver'))
            error('rp:usrp', ['No esta instalado el "Communications Toolbox Support ' ...
                'Package for USRP Radio" (Add-Ons > Get Hardware Support Packages).']);
        end
        radios = findsdru;
        ok = find(strcmp({radios.Status}, 'Success'), 1);
        if isempty(ok)
            error('rp:usrp', 'No se encontro ningun USRP conectado (findsdru no devuelve "Success").');
        end
        D   = max(1, floor(30.72e6 / p.fs));   % con 2 canales el reloj maestro llega a 30,72 MHz
        spf = round(p.fs * 0.02);              % tramas de 20 ms (maximo 375000 muestras)
        h.nTramas = ceil(p.Tint / 0.02);
        h.spf = spf;
        h.rx = comm.SDRuReceiver( ...
            'Platform',         radios(ok).Platform, ...
            'SerialNum',        radios(ok).SerialNum, ...
            'ChannelMapping',   [1 2], ...
            'CenterFrequency',  p.fc, ...
            'Gain',             p.ganancia, ...
            'MasterClockRate',  D * p.fs, ...
            'DecimationFactor', D, ...
            'SamplesPerFrame',  spf, ...
            'OutputDataType',   'double', ...
            'EnableBurstMode',  true, ...       % rafaga: garantiza muestras contiguas
            'NumFramesInBurst', h.nTramas);
        varargout{1} = h;

    case 'capturar'
        h = varargin{1};
        datos = complex(zeros(h.spf * h.nTramas, 2));
        for k = 1:h.nTramas
            len = 0; intentos = 0;
            while len == 0
                [d, len] = h.rx();
                intentos = intentos + 1;
                if intentos > 200
                    error('rp:usrp', 'El USRP no entrega muestras.');
                end
            end
            datos((k-1)*h.spf + (1:h.spf), :) = d;
        end
        varargout{1} = datos(:, 1);
        varargout{2} = datos(:, 2);

    case 'cerrar'
        h = varargin{1};
        if ~isempty(h) && isfield(h, 'rx'), release(h.rx); end
end
end
