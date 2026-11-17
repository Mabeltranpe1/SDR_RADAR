function [T, ruido] = rp_cfar(P, guarda, entren, usable)
%RP_CFAR  CA-CFAR 2D: cuantas veces supera cada celda al ruido de sus vecinas.
%
% Para cada celda se promedia la potencia de un anillo de celdas vecinas
% (entrenamiento), dejando un hueco (guarda) para que el propio eco no se
% cuente como ruido. T = P / ruido_local. Asi el umbral se adapta solo si el
% piso de ruido sube o baja.
%
% usable : mapa logico; las celdas en false no se usan como ruido ni se evaluan.

if nargin < 4 || isempty(usable), usable = true(size(P)); end
g = 2*guarda + 1;
t = g + 2*entren;
k = ones(t);
k(entren(1)+1:entren(1)+g(1), entren(2)+1:entren(2)+g(2)) = 0;

suma   = conv2(P .* usable, k, 'same');
cuenta = conv2(double(usable), k, 'same');
ruido  = suma ./ max(cuenta, 1);
T = P ./ max(ruido, realmin);
T(~usable | cuenta < 8) = 0;
end
