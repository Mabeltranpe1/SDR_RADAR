function p = rp_parametros()
%RP_PARAMETROS  Parametros por defecto del radar pasivo (edita aqui o desde la GUI).
%
% Iluminador: eNB 525041, LTE banda 7, bajada 2652,5 MHz, 15 MHz de ancho.

p.fc       = 2652.5e6;  % Hz. Frecuencia central de la celda LTE
p.fs       = 7.68e6;    % Hz. Muestras por segundo. Mas fs = mejor resolucion en distancia
                        %     (c/fs por celda: 39 m a 7,68 MHz; 19,5 m a 15,36 MHz)
p.Tint     = 0.2;       % s.  Tiempo de integracion de cada cuadro. Mas T = mas sensibilidad
                        %     y mejor resolucion Doppler (1/T Hz)
p.Tlote    = 1e-3;      % s.  Duracion de cada lote; fija el Doppler visible: +-1/(2*Tlote) = +-500 Hz
p.dist_max = 1500;      % m.  Maxima distancia biestatica (diferencia de caminos) del mapa
p.dist_min = 40;        % m.  Se ignora lo mas cercano que esto (residuo de la senal directa)
p.fd_min   = 15;        % Hz. Se ignora |Doppler| menor: ahi vive lo quieto (edificios, torre)
p.fd_max   = 400;       % Hz. Se ignora |Doppler| mayor (un dron a 20 m/s da ~350 Hz a 2,65 GHz)
p.eca_neg  = 4;         % coeficientes "adelantados" del cancelador (senal de banda limitada)
p.cfar_guarda = [2 1];  % celdas de guarda  [Doppler, distancia] a cada lado
p.cfar_entren = [8 4];  % celdas de entrenamiento [Doppler, distancia] a cada lado
p.M        = 3;         % alerta si hay deteccion en M ...
p.N        = 5;         % ... de los ultimos N cuadros
p.md_banda = 150;       % Hz. Banda del micro-Doppler alrededor del eco (Chadwick: +-150 Hz)
p.ganancia = 40;        % dB. Ganancia del USRP (0-76). Subir hasta poco antes de saturar
end
