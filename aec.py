"""Acoustic echo canceller (partitioned-block frequency-domain NLMS, numpy only). It learns how the robot's own voice reaches the microphone (delay + room) and subtracts it,
so what is left is the room plus whoever talks over the robot. 16 kHz mono, 30 ms blocks, 12 partitions = filter covers 360 ms (device delay about 130 ms + room echo).
Near-end (you talking) freezes the learning, so your voice is not learned away."""
import numpy as np
class EchoCanceller:
    def __init__(self, B=480, P=12, mu=0.6):
        self.B, self.P, self.mu = B, P, mu
        self.W = np.zeros((P, B+1), np.complex128); self.X = np.zeros((P, B+1), np.complex128); self.xbuf = np.zeros(2*B); self.pw = np.full(B+1, 1e-2)
        self.erle_num = self.erle_den = 1e-9
    def process(self, mic, ref, adapt=True):
        """mic, ref: float arrays of B samples (int16 scale). Returns the echo-cancelled mic block."""
        B = self.B; self.xbuf = np.concatenate([self.xbuf[B:], ref]); Xf = np.fft.rfft(self.xbuf)
        self.X = np.roll(self.X, 1, axis=0); self.X[0] = Xf
        y = np.fft.irfft((self.W*self.X).sum(0))[B:]; e = mic - y
        self.pw = 0.9*self.pw + 0.1*np.abs(Xf)**2
        py, pe = float(np.mean(y**2)) + 1e-9, float(np.mean(e**2)) + 1e-9
        self.erle_num = 0.95*self.erle_num + 0.05*float(np.mean(mic**2)); self.erle_den = 0.95*self.erle_den + 0.05*pe
        near_end = self.erle_db() > 8 and pe > 2.0*py and float(np.mean(mic**2)) > 4*py     # once the filter works: far more energy than the echo model explains = someone is talking, do not learn it away
        if adapt and not near_end and float(np.mean(ref**2)) > 1.0:
            E = np.fft.rfft(np.concatenate([np.zeros(B), e])); norm = self.P*self.pw + 1e-2*self.P*float(np.mean(self.pw)) + 1e-3
            G = np.conj(self.X)*E/norm; g = np.fft.irfft(G, axis=1); g[:, B:] = 0; self.W += self.mu*np.fft.rfft(g, axis=1)
        return e
    def erle_db(self): return 10*np.log10(self.erle_num/self.erle_den)
