%% LECCIÓN 1: VECTORES, GRÁFICAS, SCRIPTS Y FUNCIONES
% Cómo usar este archivo:
%   - Cada bloque que empieza con "%%" es una SECCIÓN. Pon el cursor dentro
%     y pulsa Ctrl+Enter para correr SOLO esa sección.
%   - Donde dice "TU TURNO" escribes tú el código. No hay solución aquí:
%     me cuentas qué te salió y lo revisamos.
%   - Las variables que creas quedan en el "Workspace" (panel derecho).
%     Puedes hacer doble clic en una para verla como tabla.

%% 1.1 Variables y el punto y coma
clear; close all; clc;          % borra variables, cierra figuras, limpia consola

c  = 299792458                  % sin ";" MATLAB te muestra el resultado
fc = 2652.5e6;                  % con ";" lo calcula en silencio
lambda = c/fc;                  % longitud de onda del iluminador LTE (m)
fprintf('lambda = %.2f cm\n', lambda*100)   % imprimir con formato, como printf de C

%% 1.2 Vectores: la idea central de MATLAB
% En MATLAB casi todo es una matriz. Un vector es una matriz de 1xN o Nx1.
v  = [0 5 10 15 20]             % vector FILA (1x5), elementos separados por espacio
v2 = 0:5:20                     % lo mismo: inicio:paso:fin
v3 = linspace(0, 20, 5)         % lo mismo: 5 puntos equiespaciados entre 0 y 20
size(v)                         % [filas columnas]
vcol = v.'                      % .' transpone -> vector COLUMNA (5x1)
v(1)                            % OJO: los índices empiezan en 1, no en 0
v(end)                          % último elemento
v(2:3)                          % del 2 al 3

%% 1.3 Operaciones "elemento a elemento" (lo que más errores da)
a = [1 2 3];
b = [4 5 6];
a + b          % suma elemento a elemento: siempre funciona
a .* b         % producto elemento a elemento -> [4 10 18]
a ./ b         % división elemento a elemento
a .^ 2         % potencia elemento a elemento
% a * b        % <- descomenta esta línea: ¿qué error da y por qué?
%                (pista: * es producto MATRICIAL, (1x3)*(1x3) no cuadra)
a * b.'        % producto matricial (1x3)*(3x1) = producto punto -> 32

%% 1.4 Física: el Doppler de un blanco
% Para un radar MONOESTÁTICO (emisor y receptor en el mismo sitio), un
% blanco que se acerca a velocidad radial v produce un corrimiento
%       fd = 2 v / lambda
% (el factor 2 es porque el camino ida+vuelta cambia 2 metros por cada
% metro que avanza el blanco). En nuestro radar pasivo (biestático) el
% factor es distinto según la geometría, pero el orden de magnitud es éste.

v_dron = 0:0.5:20;                  % velocidades radiales de 0 a 20 m/s
% TU TURNO (a): calcula fd para TODO el vector v_dron en UNA línea,
%               sin bucle for. Llama al resultado fd.

% TU TURNO (b): grafica fd contra v_dron. Usa:
%   figure; plot(x, y); grid on; xlabel('...'); ylabel('...'); title('...')
%   Etiqueta los ejes con unidades.

% PREGUNTA: ¿cuántos Hz de Doppler produce el dron a 10 m/s?
%           Compáralo con los ±500 Hz que mira la GUI de alerta.

%% 1.5 Varias curvas en una misma gráfica
% Ahora compara con un iluminador de otra banda: LTE 850 MHz.
% TU TURNO (c): calcula fd_850 para v_dron con fc = 850e6 y dibújala en la
%   MISMA figura que la anterior. Necesitas:  hold on   (y luego legend(...)).
% PREGUNTA: ¿qué banda "ve" mejor el movimiento lento del dron y por qué,
%           pensando en la longitud de onda?

%% 1.6 Un tono en el tiempo (prepara la Lección 2)
fs = 10e3;                          % tasa de muestreo: 10 000 muestras/s
t  = (0:999)/fs;                    % 1000 muestras -> 0,1 s
x  = cos(2*pi*177*t);               % un tono de 177 Hz
figure; plot(t*1e3, x); grid on
xlabel('t (ms)'); ylabel('x'); title('Tono de 177 Hz')
% TU TURNO (d): usa xlim([0 20]) para ver solo los primeros 20 ms y cuenta
%   cuántos ciclos hay. ¿Cuadra con 177 Hz?

%% 1.7 Funciones: el paso de script a herramienta reutilizable
% Un SCRIPT (como este archivo) corre de arriba abajo y usa el Workspace.
% Una FUNCIÓN recibe entradas, devuelve salidas y tiene sus variables
% propias (no ensucia el Workspace). Los rp_*.m de la GUI son funciones.
%
% TU TURNO (e): crea un archivo NUEVO llamado  doppler_hz.m  en esta misma
% carpeta con este esqueleto y complétalo:
%
%     function fd = doppler_hz(v, fc)
%     % DOPPLER_HZ  Corrimiento Doppler monoestático (Hz).
%     %   v  : velocidad radial (m/s), puede ser un vector
%     %   fc : frecuencia de la portadora (Hz)
%         c = 299792458;
%         fd = ... ;   % <- completa
%     end
%
% REGLA: el nombre del archivo debe ser igual al nombre de la función.
% Luego pruébala aquí:
%   doppler_hz(10, 2652.5e6)
%   help doppler_hz            % <- ¿qué te muestra? (sale de los comentarios)

%% 1.8 Ayuda integrada (úsala siempre)
%   doc plot        -> documentación completa con ejemplos
%   help linspace   -> ayuda corta en la consola
%   whos            -> lista las variables con su tamaño y tipo
