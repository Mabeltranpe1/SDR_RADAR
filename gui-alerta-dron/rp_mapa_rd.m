function [P, dop, dist] = rp_mapa_rd(ref, vig, fs, L, nlags)
%RP_MAPA_RD  Mapa distancia-Doppler por correlacion cruzada (metodo de lotes).
%
% Idea fisica: el eco es la referencia retardada tau (camino mas largo) y
% girando en fase a fd (Doppler). Se corta la grabacion en lotes de L muestras;
% en cada lote se correlaciona vigilancia con referencia (da el retardo), y
% luego una FFT a lo largo de los lotes mide como gira la fase de lote en lote
% (da el Doppler).
%
% P    : potencia, filas = Doppler, columnas = distancia
% dop  : eje Doppler (Hz)
% dist : distancia biestatica = (torre->dron->receptor) - (torre->receptor), en m

c = 299792458;
ref = ref(:); vig = vig(:);
N = min(numel(ref), numel(vig));
M = floor((N - nlags) / L);

R = reshape(ref(1:M*L), L, M);
idx = bsxfun(@plus, (1:L+nlags).', (0:M-1)*L);
S = vig(idx);

nfft = 2^nextpow2(L + nlags);
X = ifft(fft(S, nfft, 1) .* conj(fft(R, nfft, 1)), [], 1);
X = X(1:nlags, :);                              % retardo x lote

win = 0.5 - 0.5*cos(2*pi*(0:M-1)/(M-1));        % ventana de Hann
Y = fftshift(fft(bsxfun(@times, X, win), [], 2), 2);

P = abs(Y.').^2;                                % Doppler x distancia
dop = ((0:M-1) - floor(M/2)) * fs / (L*M);
dist = (0:nlags-1) * c / fs;
end
