"""Sintetizador simples de violino (harmónicos + vibrato) para testar o «professor que ouve»."""
import io, wave, numpy as np
def synth(notes, sr=22050, gap=0.03, seed=1):
    """notes: [(midi_float, seconds)] — tom tipo violino (harmónicos + vibrato + ruído de arco)."""
    rng=np.random.default_rng(seed); out=[]
    for m,d in notes:
        t=np.arange(int(sr*max(0.05,d-gap)))/sr
        f=440*2**((m-69)/12)*(1+0.003*np.sin(2*np.pi*5.5*t))
        ph=2*np.pi*np.cumsum(f)/sr
        y=sum((0.9**k)/k*np.sin(k*ph) for k in range(1,9))
        env=np.minimum(1,t/0.02)*np.minimum(1,(t[-1]-t+1e-3)/0.03)
        out+= [0.25*y*env+0.003*rng.standard_normal(len(t)), np.zeros(int(sr*gap))]
    x=np.concatenate(out); x=(x/np.abs(x).max()*0.6*32767).astype('<i2')
    b=io.BytesIO(); w=wave.open(b,'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(x.tobytes()); w.close()
    return b.getvalue()
