function r = rp_procesar(ref, vig, p, mascara)
%RP_PROCESAR  Un cuadro completo: cancelacion -> mapa -> CFAR -> estadistico.
%
% ref, vig : muestras complejas de los dos canales (misma longitud)
% p        : parametros (rp_parametros)
% mascara  : opcional, celdas utilizables (false = celda "sucia" de la calibracion)
%
% r.pico_dB es el numero que decide: el mayor cociente celda/ruido local del
% mapa (en dB), fuera de la zona de Doppler ~ 0.

c = 299792458;
ref = ref(:); vig = vig(:);
r.saturacion = mean(max(abs(real(vig)), abs(imag(vig))) >= 0.99 | ...
                    max(abs(real(ref)), abs(imag(ref))) >= 0.99);
ref = ref - mean(ref);
vig = vig - mean(vig);

L     = round(p.fs * p.Tlote);
nlags = ceil(p.dist_max * p.fs / c) + 1;

[vc, r.canc_dB] = rp_eca(ref, vig, nlags + 4, p.eca_neg);
r.pot_ref_dBFS = 10*log10(mean(abs(ref).^2));
r.pot_vig_dBFS = 10*log10(mean(abs(vig).^2));
r.pot_res_dBFS = 10*log10(mean(abs(vc).^2));

[P, dop, dist] = rp_mapa_rd(ref, vc, p.fs, L, nlags);

fuera_cero = repmat(abs(dop(:)) >= p.fd_min, 1, numel(dist));
if nargin < 4 || isempty(mascara) || ~isequal(size(mascara), size(P))
    mascara = true(size(P));
end
usable = fuera_cero & mascara;
zona = usable & repmat(abs(dop(:)) <= p.fd_max, 1, numel(dist)) ...
              & repmat(dist >= p.dist_min, numel(dop), 1);

T = rp_cfar(P, p.cfar_guarda, p.cfar_entren, usable);
T(~zona) = 0;

piso = mean(P(usable));
[Tmax, k] = max(T(:));
[i, j] = ind2sub(size(T), k);

% Indicador secundario de micro-Doppler: energia en la misma distancia, a
% +-md_banda Hz del eco, sin contar el propio eco (+-3 celdas) ni Doppler ~ 0.
df = dop(2) - dop(1);
banda = abs(dop(:) - dop(i)) <= p.md_banda & abs(dop(:) - dop(i)) > 3*df ...
        & usable(:, j);
if any(banda)
    r.micro_dB = 10*log10(mean(P(banda, j)) / piso);
else
    r.micro_dB = NaN;
end

r.pico_lin  = Tmax;
r.pico_dB   = 10*log10(max(Tmax, realmin));
r.pico_fd   = dop(i);
r.pico_dist = dist(j);
r.T         = T;
r.mapa_dB   = 10*log10(P / piso);
r.dop       = dop;
r.dist      = dist;
end
