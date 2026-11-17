function [palas, fase_bujes] = md_rotores(t, lambda, b, geo)
%MD_ROTORES  Eco de las palas de un multirrotor (modelo de Chen), con la
% posicion real de cada motor.
%
% FISICA. Un punto del dron desplazado un vector r respecto al centro agrega
% al camino torre->punto->receptor una longitud b.r (b = vector biestatico),
% es decir, una fase -2*pi*(b.r)/lambda. Para un punto de una pala del rotor m:
%       r = h_m (posicion del buje del motor) + l*[cos(a) sin(a) 0] (sobre la pala)
% Por eso cada rotor lleva:
%   1) una fase FIJA por la posicion del buje:  exp(-j*2*pi*(b.h_m)/lambda)
%      Con bujes separados ~10 cm y lambda = 11,3 cm, esa fase cambia varios
%      radianes de un motor a otro: los ecos de los 4 rotores llegan con fases
%      distintas e interfieren (como 4 rendijas de un experimento de Young).
%   2) la firma de Chen de sus palas: L*sinc(X)*exp(-jX), X = (k*L/2)*cos(a - psi)
% Si el dron gira sobre su eje (yaw), los bujes se mueven y la fase 1) cambia en
% el tiempo: aparece un Doppler pequeno extra (hasta |b_h|*w*r/lambda).
%
% t      : tiempos (s), columna
% lambda : longitud de onda (m)
% b      : vector biestatico [bx by bz] (adimensional)
% geo    : estructura con
%   .pos      (M x 2) bujes en ejes del dron, x = nariz, y = izquierda (m)
%   .sentido  (M x 1) +1 = antihorario, -1 = horario (visto desde arriba)
%   .f_rot    (M x 1) vueltas por segundo de cada motor
%   .a0       (M x 1) angulo inicial de las palas (rad)
%   .n_palas, .L_pala
%   .rumbo    rumbo del dron (rad, 0 = nariz hacia el este = eje x)
%   .giro     velocidad de giro yaw (rad/s)
%
% palas      : suma de los ecos de todas las palas (sin normalizar)
% fase_bujes : fase fija de cada buje en t = 0 (rad), para imprimirla

sinc_ = @(X) (sin(X) + (X == 0)) ./ (X + (X == 0));
b_h = norm(b(1:2));
psi = atan2(b(2), b(1));
k   = 2*pi*b_h / lambda;
M   = size(geo.pos, 1);

rumbo_t = geo.rumbo + geo.giro * t;          % orientacion del dron en el tiempo
palas = zeros(size(t));
fase_bujes = zeros(M, 1);
for m = 1:M
    % posicion del buje en ejes del mundo (rotada por el rumbo)
    hx = geo.pos(m,1)*cos(rumbo_t) - geo.pos(m,2)*sin(rumbo_t);
    hy = geo.pos(m,1)*sin(rumbo_t) + geo.pos(m,2)*cos(rumbo_t);
    fase_buje = -2*pi*(b(1)*hx + b(2)*hy) / lambda;
    fase_bujes(m) = fase_buje(1);
    for q = 0:geo.n_palas-1
        % angulo de la pala en el mundo = rumbo + giro propio del motor
        a = rumbo_t + geo.sentido(m)*2*pi*geo.f_rot(m)*t + geo.a0(m) + 2*pi*q/geo.n_palas;
        X = (k*geo.L_pala/2) * cos(a - psi);
        palas = palas + exp(1j*fase_buje) .* (geo.L_pala * sinc_(X) .* exp(-1j*X));
    end
end
end
