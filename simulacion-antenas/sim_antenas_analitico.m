%% sim_antenas_analitico.m  -  Sin toolboxes: patron de dipolo + factor de arreglo
% Fisica: campo lejano = (patron de un elemento) x (factor de arreglo).
% El factor de arreglo es pura interferencia: suma de fasores exp(j*k*d*n*sin(theta)).
clear; close all;
c = 299792458; f0 = 1.88e9; lambda = c/f0; k = 2*pi/lambda;
th = linspace(-pi/2, pi/2, 1801);          % angulo respecto a la normal del arreglo

%% Elemento: dipolo de media onda (patron en el plano H es omnidireccional,
% en el plano E: cos(pi/2*cos(t))/sin(t)). Directividad teorica 1.64 = 2.15 dBi
t = linspace(1e-6, pi-1e-6, 2000);
Edip = cos(pi/2*cos(t))./sin(t);
Ddip = 2/trapz(t, Edip.^2.*sin(t));
fprintf('Dipolo lambda/2: D = %.2f (%.2f dBi)\n', Ddip, 10*log10(Ddip));

%% Arreglo lineal de N elementos (p.ej. 4 puertos del panel) separados d
N = 4; d = lambda/2;
for th0 = deg2rad([0 30])                  % direccion de apuntamiento (fase aplicada)
    n = (0:N-1).';
    AF = sum(exp(1j*k*d*n*(sin(th)-sin(th0))), 1)/N;
    figure; polarplot(th, max(20*log10(abs(AF)), -40)); rlim([-40 0]);
    thetalim([-90 90]); title(sprintf('Factor de arreglo N=%d, d=\\lambda/2, apunta %d grados', N, round(rad2deg(th0))));
end
% Ancho de haz aprox. (rad) ~ 0.886*lambda/(N*d) en la normal
fprintf('Ancho de haz -3 dB aprox (N=%d, d=lambda/2): %.1f grados\n', N, rad2deg(0.886*lambda/(N*d)));

%% Ganancia aproximada de una Yagi a partir de su largo (regla empirica)
% G ~ 10*log10(5*L/lambda)+2  (dBi)  para L = largo del boom
L = [0.5 1 2 3]*lambda;
disp(table(L.'/lambda, 10*log10(5*L.'/lambda)+2, 'VariableNames', {'L_sobre_lambda','G_dBi_aprox'}));
