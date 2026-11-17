%% TEMA 1: SEÑALES IQ Y MUESTREO COMPLEJO
% Ejercicios 1 y 2: solo MATLAB base (sin toolboxes).
% Ejercicio 3: requiere el USRP-2901 y el "Communications Toolbox Support
% Package for USRP Radio". Corre cada sección con Ctrl+Enter.
clear; close all;

fs = 23.04e6;     % tasa de muestreo para LTE de 15 MHz (muestras complejas/s)
c  = 3e8;         % velocidad de la luz (m/s)

%% EJERCICIO 1: el sentido de giro del fasor (frecuencias +1 MHz y -1 MHz)
N  = 4096;
t  = (0:N-1).'/fs;
f1 = 1e6;
xp = exp( 1i*2*pi*f1*t);   % fasor que gira antihorario: f_c + 1 MHz
xn = exp(-1i*2*pi*f1*t);   % fasor que gira horario:     f_c - 1 MHz

k = 1:60;                  % primeras 60 muestras (~2,6 us)
figure('Name','E1: I y Q');
subplot(2,1,1); plot(t(k)*1e6, real(xp(k)), '-o', t(k)*1e6, imag(xp(k)), '-x');
title('+1 MHz'); legend('I','Q'); xlabel('t (\mus)'); grid on
subplot(2,1,2); plot(t(k)*1e6, real(xn(k)), '-o', t(k)*1e6, imag(xn(k)), '-x');
title('-1 MHz'); legend('I','Q'); xlabel('t (\mus)'); grid on
% PREGUNTA: ¿qué curva es idéntica en ambos casos y cuál cambia?

f = (-N/2:N/2-1).'*fs/N;                       % eje de frecuencias (Hz)
espectro_dB = @(x) 20*log10(abs(fftshift(fft(x)))/N + 1e-9);
figure('Name','E1: espectro');
plot(f/1e6, espectro_dB(xp), f/1e6, espectro_dB(real(xp)), '--');
legend('complejo I+jQ','solo I (real)'); xlabel('f - f_c (MHz)'); ylabel('dB');
xlim([-fs/2 fs/2]/1e6); grid on
% PREGUNTA: con solo I, ¿por qué aparece un pico "fantasma" en -1 MHz?
% (Los lóbulos laterales son "fuga espectral": se explica en el Tema 2.)

figure('Name','E1: plano complejo');
plot(real(xp(k)), imag(xp(k)), '-o'); axis equal; grid on
xlabel('I'); ylabel('Q'); title('El fasor de +1 MHz recorre un círculo');

%% EJERCICIO 2: un eco con retardo y Doppler (radar pasivo de juguete)
% La señal LTE se parece mucho a ruido complejo, así que la imitamos así.
N2  = 2^20;                         % ~45 ms de señal
t2  = (0:N2-1).'/fs;
ref = (randn(N2,1) + 1i*randn(N2,1))/sqrt(2);   % canal de referencia (torre)

Rextra = 300;                       % distancia bistática extra del eco (m)
d      = round(Rextra/c*fs);        % retardo en muestras
fd     = 200;                       % Doppler del blanco (Hz)
ruido  = 0.05*(randn(N2,1) + 1i*randn(N2,1))/sqrt(2);
eco    = 0.1*[zeros(d,1); ref(1:end-d)] .* exp(1i*2*pi*fd*t2) + ruido;

fprintf('Retardo real: %d muestras = %.0f m (1 muestra = %.1f m)\n', d, d*c/fs, c/fs);

% 2a) Distancia: correlación cruzada por FFT en un bloque corto
Nb = 4096;
r  = ifft(fft(eco(1:Nb)) .* conj(fft(ref(1:Nb))));
figure('Name','E2a: correlación');
plot((0:99)*c/fs, abs(r(1:100))); grid on
xlabel('distancia bistática extra (m)'); ylabel('|correlación|');
[~, im] = max(abs(r));
fprintf('Retardo estimado: %d muestras\n', im-1);

% 2b) Doppler: alineo el eco y "quito" la señal de la torre multiplicando
% por el conjugado. Lo que queda es un fasor que gira a fd.
z  = eco(d+1:end) .* conj(ref(1:end-d));
Z  = fftshift(fft(z, N2));
f2 = (-N2/2:N2/2-1).'*fs/N2;
figure('Name','E2b: Doppler');
plot(f2, 20*log10(abs(Z)/max(abs(Z)))); xlim([-1000 1000]); grid on
xlabel('frecuencia Doppler (Hz)'); ylabel('dB');
[~, ifd] = max(abs(Z));
fprintf('Doppler estimado: %.0f Hz (resolución %.0f Hz)\n', f2(ifd), fs/N2);

% PREGUNTAS:
%  - Cambia fd a -200. ¿Qué cambia? ¿Se podría saber el signo sin Q?
%  - Cambia Rextra a 305 m. ¿Por qué el retardo estimado no cambia?
%  - Pon Nb = 2^20 en 2a con fd = 200. ¿Por qué se degrada el pico?
%    (pista: cuántas vueltas da el fasor Doppler en ese tiempo)

%% EJERCICIO 3 (con el USRP-2901): ver la torre LTE en los dos canales
% Descomenta y pon tu número de serie (lo da el comando findsdru).
% rx = comm.SDRuReceiver('Platform','B210', 'SerialNum','TU_SERIAL', ...
%      'CenterFrequency',2652.5e6, 'MasterClockRate',23.04e6, ...
%      'DecimationFactor',1, 'Gain',40, 'ChannelMapping',[1 2], ...
%      'SamplesPerFrame',2^16, 'OutputDataType','double');
% for k = 1:5, x = rx(); end          % descarta los primeros bloques
% release(rx);
%
% Nf = 1024; nb = floor(size(x,1)/Nf);
% P  = zeros(Nf,2);
% for ch = 1:2
%     X = reshape(x(1:Nf*nb,ch), Nf, nb);
%     P(:,ch) = mean(abs(fftshift(fft(X),1)).^2, 2);   % espectro promediado
% end
% fx = (-Nf/2:Nf/2-1)*fs/Nf;
% figure; plot(fx/1e6, 10*log10(P)); grid on
% xlabel('f - 2652,5 MHz (MHz)'); ylabel('dB (relativo)'); legend('canal 1','canal 2');
%
% % Coherencia: fase relativa entre canales (repite la captura varias veces)
% fprintf('Fase relativa canal1-canal2: %.1f grados\n', ...
%         angle(mean(x(:,1).*conj(x(:,2))))*180/pi);
%
% PREGUNTAS:
%  - ¿Cuánto mide de ancho el bloque LTE? (esperado: ~13,5 MHz útiles de 15)
%  - ¿Qué hay en el centro exacto (0 MHz)? ¿Es de la torre o del USRP?
%  - ¿La fase relativa entre canales se mantiene entre capturas sin
%    reiniciar el equipo? Eso es lo que significa "coherente".
