r  = findsdru;
rx = comm.SDRuReceiver('Platform','B210', 'SerialNum', r(1).SerialNum, ...
    'ChannelMapping', 1, ...          % canal A
    'CenterFrequency', 98.5e6, ...    % emisora FM de tu ciudad
    'Gain', 30, ...                   % dB (rango 0 a 76)
    'MasterClockRate', 20e6, ...
    'DecimationFactor', 10, ...       % 20e6/10 = 2 MS/s
    'SamplesPerFrame', 2e5, ...
    'OutputDataType', 'double');
fs = rx.MasterClockRate / rx.DecimationFactor;

for k = 1:5                           % las primeras tramas pueden venir incompletas
    [x, len, overrun] = rx();
end
release(rx);

fprintf('muestras: %d, overrun: %d\n', len, overrun);
fprintf('recorte: %.1e (debe ser < 1e-4)\n', mean(abs(real(x)) > 0.99 | abs(imag(x)) > 0.99));
fprintf('potencia: %.1f dBFS\n', 10*log10(mean(abs(x).^2)));

N = 4096;
X = reshape(x(1:floor(numel(x)/N)*N), N, []);
P = mean(abs(fftshift(fft(X .* hann(N)), 1)).^2, 2);
f = (-N/2:N/2-1)' * fs / N;
plot((rx.CenterFrequency + f)/1e6, 10*log10(P)); grid on
xlabel('Frecuencia (MHz)'); ylabel('Potencia (dB relativos)');