% ver_tono.m  -  Espectro en vivo alrededor del tono del nRF24 (USRP-2901, MATLAB)
% Necesita el "Communications Toolbox Support Package for USRP Radio".
% El SDR se centra 0,5 MHz por debajo del tono para no confundirlo con la
% raya propia que el receptor muestra siempre en 0 Hz.

canal    = 50;                  % canal del nRF24: f = 2400 + canal MHz
ganancia = 10;                  % dB (0..76). Empieza bajo: el transmisor está cerca
f_tono   = (2400 + canal)*1e6;
f_sdr    = f_tono - 0.5e6;

r  = findsdru;
rx = comm.SDRuReceiver('Platform','B210', 'SerialNum', r(1).SerialNum, ...
    'ChannelMapping', 1, 'CenterFrequency', f_sdr, 'Gain', ganancia, ...
    'MasterClockRate', 30.72e6, 'DecimationFactor', 8, ...   % 3,84 MS/s
    'SamplesPerFrame', 8192*16, 'OutputDataType', 'double');
fs = rx.MasterClockRate / rx.DecimationFactor;
N  = 8192;
f  = (-N/2:N/2-1)' * fs / N;
w  = hann(N);
lejos = abs(f) > 20e3;

figure; h = plot((f_sdr + f)/1e6, -100*ones(N,1)); grid on; hold on
xline(f_tono/1e6, 'r--'); ylim([-140 0])
xlabel('Frecuencia (MHz)'); ylabel('Potencia (dBFS por bin)')
disp('Cierra la figura para salir.')
while ishandle(h)
    [x, len] = rx();
    if len == 0, continue, end
    X = reshape(x(1:floor(numel(x)/N)*N), N, []);
    P = 10*log10(mean(abs(fftshift(fft(X .* w), 1)).^2, 2) / sum(w)^2 + 1e-20);
    Pm = P; Pm(~lejos) = -inf; [pk, i] = max(Pm);
    sat = mean(abs(real(x)) > 0.95 | abs(imag(x)) > 0.95) > 1e-4;
    set(h, 'YData', P)
    title(sprintf('pico %.4f MHz (desvío %+.1f kHz), %.1f dBFS, S/R %.1f dB %s', ...
        (f_sdr+f(i))/1e6, (f_sdr+f(i)-f_tono)/1e3, pk, pk-median(P), ...
        repmat('¡SATURADO!', 1, sat)))
    drawnow limitrate
end
release(rx);
