%% sim_antenas_toolbox.m  -  Radar pasivo LTE: simulacion de antenas (Antenna Toolbox)
% Requiere Antenna Toolbox. Verificar con:  license('test','Antenna_Toolbox')  -> 1
% Metodo: MATLAB resuelve las corrientes en los conductores (Metodo de Momentos)
% y de ahi calcula el campo lejano (patron), la ganancia y la impedancia de entrada.
clear; close all;
f0 = 1.88e9;                 % frecuencia central (banda LTE 2/1900 MHz, ajustar a la torre real)
c  = physconst('LightSpeed');
lambda = c/f0;
fbar = linspace(0.8e9, 2.7e9, 61);   % barrido para ver ancho de banda
Z0 = 50;                     % impedancia del cable/SDR

%% 1) YAGI-UDA disenada para f0 (antena de REFERENCIA, apunta a la torre)
yagi = design(yagiUda, f0);
yagi.NumDirectors = 6;       % mas directores -> mas ganancia, haz mas estrecho
yagi = design(yagi, f0);
figure; show(yagi); title('Yagi-Uda geometria');
figure; pattern(yagi, f0); title('Yagi: patron 3D (dBi)');

[D,az,el] = pattern(yagi, f0);
fprintf('Yagi: ganancia (directividad) maxima = %.1f dBi\n', max(D(:)));
% La Yagi del toolbox apunta por defecto hacia +z (elevacion 90 grados)
figure; patternElevation(yagi, f0, 0); title('Yagi: corte plano E');
bwE = beamwidth(yagi, f0, 0, 1:1:360);
fprintf('Yagi: ancho de haz -3 dB (plano E) = %.0f grados\n', bwE(1));

figure; vswr(yagi, fbar, Z0); title('Yagi: ROE vs frecuencia');
figure; s = sparameters(yagi, fbar, Z0); rfplot(s); title('Yagi: S11 (dB)');
% Observacion: la Yagi es RESONANTE -> buena ROE solo en ~5-10% alrededor de f0.

%% 2) LOG-PERIODICA (LPDA): lo que realmente son las "Yagi 824-2700 MHz" baratas
lp = lpda;                   % LPDA impresa por defecto; ajustar dimensiones si hace falta
figure; show(lp); title('LPDA geometria');
figure; vswr(lp, fbar, Z0); title('LPDA: ROE vs frecuencia (banda ancha)');
figure; pattern(lp, f0); title('LPDA: patron 3D a f0');

%% 3) PANEL de 4 puertos ~ arreglo 2x2 de parches (antena de VIGILANCIA / angulo)
patch = design(patchMicrostrip, f0);
arr = rectangularArray('Element', patch, 'Size', [2 2], ...
      'RowSpacing', lambda/2, 'ColumnSpacing', lambda/2);
figure; show(arr); title('Panel 2x2');
figure; pattern(arr, f0); title('Panel 2x2: patron con los 4 puertos en fase');
% Acoplamiento entre puertos (importante para angulo de llegada)
S4 = sparameters(arr, f0, Z0);
disp('Matriz S (4x4) en dB a f0:'); disp(20*log10(abs(S4.Parameters)));
% Patron de UN solo puerto (los otros terminados en 50 ohm):
figure; pattern(arr, f0, 'ElementNumber', 1, 'Termination', Z0);
title('Panel: patron embebido del puerto 1');
