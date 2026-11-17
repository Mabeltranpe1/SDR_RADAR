function [out, canc_dB, w] = rp_eca(ref, vig, ntaps, nneg)
%RP_ECA  Cancela en el canal de vigilancia la senal directa y los ecos quietos.
%
% Idea fisica: la vigilancia contiene copias retardadas de la referencia (la
% torre directa y sus rebotes en edificios), millones de veces mas fuertes que
% el eco del dron. Se busca por minimos cuadrados la combinacion lineal
%     e[n] = sum_k w_k * ref[n - k],   k = -nneg ... ntaps-1
% que mejor explica la vigilancia, y se resta. Lo que se mueve (Doppler ~= 0)
% no es una copia fija de la referencia y sobrevive.
%
% Las correlaciones se calculan con FFT (teorema de Wiener-Khinchin).

ref = ref(:); vig = vig(:);
N = numel(vig);
K = ntaps + nneg;
nfft = 2^nextpow2(2*N);
Rf = fft(ref, nfft);
Sf = fft(vig, nfft);

a = ifft(abs(Rf).^2);            % autocorrelacion de la referencia
a = a(1:K);
a(1) = real(a(1)) * (1 + 1e-7);  % regularizacion minima (matriz mal condicionada)
b = ifft(Sf .* conj(Rf));        % correlacion vigilancia-referencia
b = [b(nfft-nneg+1:nfft); b(1:ntaps)];   % retardos -nneg ... ntaps-1

A = toeplitz(a, conj(a));        % ecuaciones normales A*w = b
w = A \ b;

e = ifft(Rf .* fft(w, nfft));    % ref convolucionada con w
out = vig - e(1+nneg : N+nneg);

canc_dB = 10*log10(mean(abs(vig).^2) / mean(abs(out).^2));
end
