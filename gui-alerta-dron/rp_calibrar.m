function cal = rp_calibrar(picos_lin, pfa)
%RP_CALIBRAR  Fija el umbral de deteccion a partir de cuadros SIN dron.
%
% picos_lin : el maximo del mapa CFAR (lineal) de cada cuadro de linea base
% pfa       : probabilidad de falsa deteccion por cuadro que se acepta
%
% Idea fisica: el pico de cada cuadro es el maximo de miles de celdas de ruido,
% y el maximo de muchas variables independientes sigue una distribucion de
% valores extremos (Gumbel). Se ajusta por momentos y se extrapola la cola
% hasta la probabilidad pedida; con solo N cuadros, el percentil empirico no
% llega mas alla de 1/N. El umbral nunca queda por debajo del mayor pico visto.
%
% OJO: la extrapolacion supone que el entorno durante la calibracion es
% representativo. Autos, aves o personas que no estaban en la linea base
% produciran detecciones que no son drones.

x = picos_lin(:);
beta = std(x) * sqrt(6) / pi;
mu   = mean(x) - 0.5772 * beta;
u    = mu - beta * log(-log(1 - pfa));
u    = max(u, max(x));

cal.n         = numel(x);
cal.pfa       = pfa;
cal.mu        = mu;
cal.beta      = beta;
cal.umbral    = u;
cal.umbral_dB = 10*log10(u);
cal.media_dB  = 10*log10(mean(x));
cal.max_dB    = 10*log10(max(x));
end
