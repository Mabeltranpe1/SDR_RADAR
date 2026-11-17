function [ref, vig, info] = rp_sintetico(p, sim, t)
%RP_SINTETICO  Genera un cuadro simulado de los dos canales (sin hardware).
%
% Escena: receptor en el origen, torre a sim.d_torre m al oeste. La torre emite
% una senal tipo LTE (OFDM con datos al azar). Unidad de potencia: el ruido del
% receptor por muestra = 1 (0 dB).
%   referencia = torre limpia + ruido
%   vigilancia = torre directa (fuerte) + rebotes en edificios (quietos)
%                + eco del dron (retardado, con Doppler y modulacion de helices)
%                + ruido, todo cuantizado a 12 bits como el USRP
%
% sim.dron        : true/false, hay dron
% sim.eco_dB      : potencia del eco del dron respecto al ruido por muestra (dB)
% sim.directa_dB  : potencia de la senal directa en vigilancia respecto al ruido
% t               : tiempo de la escena (s); el dron va y viene entre 100 y 500 m

c = 299792458;
lambda = c / p.fc;
N = round(p.fs * p.Tint);

% --- senal de la torre: OFDM, 90 % de la banda ocupada
nfft = 1024; ncp = 72;
nsym = ceil(N / (nfft + ncp));
act = round(0.45 * nfft);
k = [2:act+1, nfft-act+1:nfft];
sc = zeros(nfft, nsym);
sc(k, :) = sign(randn(numel(k), nsym)) + 1j*sign(randn(numel(k), nsym));
s = ifft(sc, [], 1);
s = [s(end-ncp+1:end, :); s];
x = s(1:N).';
x = x / sqrt(mean(abs(x).^2));

X = fft(x);
f = [0:ceil(N/2)-1, -floor(N/2):-1].' * p.fs / N;
retardo = @(d) exp(-2j*pi*f*d/c);          % retardo fraccionario exacto

% --- parte quieta: directa + edificios (distancia biestatica, nivel bajo la directa)
edif = [150 -26; 420 -30; 800 -40];
H = ones(N, 1);
for q = 1:size(edif, 1)
    H = H + 10^(edif(q,2)/20) * exp(2j*pi*0.37*q) * retardo(edif(q,1));
end
vig = 10^(sim.directa_dB/20) * ifft(X .* H);

% --- dron: cinematica real del problema biestatico
info.dron = logical(sim.dron);
info.dist = NaN; info.fd = NaN;
if sim.dron
    tx = [-sim.d_torre, 0, 30];
    [pos, vel] = trayectoria(t, sim.v);
    R1 = norm(pos - tx);  R2 = norm(pos);
    info.dist = R1 + R2 - norm(tx);
    % Doppler = -(1/lambda) * d(R1+R2)/dt
    info.fd = -(dot(vel, pos - tx)/R1 + dot(vel, pos)/R2) / lambda;
    tt = (0:N-1).' / p.fs;
    helices = 1 + 0.3*cos(2*pi*70*tt + 1.0) + 0.15*cos(2*pi*140*tt + 2.0);
    eco = ifft(X .* retardo(info.dist)) .* exp(2j*pi*(info.fd*tt + rand)) .* helices;
    vig = vig + 10^(sim.eco_dB/20) * eco;
end

ruido = @() (randn(N,1) + 1j*randn(N,1)) / sqrt(2);
vig = vig + ruido();
ref = 10^(50/20) * x + ruido();

ref = adc(ref);
vig = adc(vig);
end

function [pos, vel] = trayectoria(t, v)
% Ida y vuelta en linea recta entre x = 100 m y x = 500 m, a 60 m de altura.
largo = 400;
u = mod(v * t, 2*largo);
if u < largo
    x = 100 + u;          sx = 1;
else
    x = 100 + 2*largo - u; sx = -1;
end
pos = [x, 50, 60];
vel = [sx * v, 0, 0];
end

function z = adc(z)
% Control de ganancia (rms = 10 % del fondo de escala) y cuantizacion a 12 bits.
z = z / sqrt(mean(abs(z).^2)) * 0.1;
z = complex(max(min(round(real(z)*2048), 2047), -2048), ...
            max(min(round(imag(z)*2048), 2047), -2048)) / 2048;
end
