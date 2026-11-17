function [S, f, t] = md_espectrograma(x, fs, nwin, hop, nfft)
%MD_ESPECTROGRAMA  Espectrograma (STFT) hecho a mano, sin Signal Processing Toolbox.
%
% Idea: se corta la senal en trozos cortos de nwin muestras (cada uno
% suavizado con una ventana de Hann), se avanza hop muestras entre trozo y
% trozo, y a cada trozo se le saca la FFT. Cada columna de S es "el espectro
% en ese instante".
%
% Compromiso de Heisenberg (el mismo de la mecanica cuantica):
%   ventana corta -> se ve CUANDO pasa algo (destellos), pero la frecuencia
%                    queda borrosa (resolucion ~ fs/nwin Hz)
%   ventana larga -> frecuencia nitida (lineas finas), pero se pierde el CUANDO
%
% x    : senal compleja (vector)
% fs   : muestras por segundo de x (Hz)
% nwin : largo de cada trozo (muestras)
% hop  : avance entre trozos (muestras)
% nfft : puntos de la FFT (>= nwin; rellenar con ceros solo suaviza el dibujo)
%
% S : potencia, filas = frecuencia (centrada en 0), columnas = tiempo
% f : eje de frecuencia (Hz), t : eje de tiempo (s, centro de cada trozo)

x = x(:);
w = 0.5 - 0.5*cos(2*pi*(0:nwin-1).'/nwin);       % ventana de Hann
inicios = 1:hop:(numel(x) - nwin + 1);
S = zeros(nfft, numel(inicios));
for q = 1:numel(inicios)
    trozo = x(inicios(q) : inicios(q)+nwin-1) .* w;
    S(:, q) = abs(fft(trozo, nfft)).^2;
end
S = fftshift(S, 1);
f = ((0:nfft-1) - floor(nfft/2)).' * fs / nfft;
t = (inicios - 1 + nwin/2) / fs;
end
