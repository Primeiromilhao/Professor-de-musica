"""Gravações de ensaio a partir de amostras REAIS de violino (pacote npm tonejs-instrument-violin-mp3, MIT).

Uso: python tests/violino_real.py <pasta com as amostras .mp3> <pasta de saída>
Gera violinista_bom.wav (escala de Sol maior limpa), violinista_ruim.wav (erros conhecidos) e esperado.json.
Erros do «ruim»: Dó5 esquecido; Mi4 +45 cents; 3.º dedo −30 cents em três cordas; Sol5 em vez de Fá#5;
durações e volume irregulares; ruído de fundo."""
import json, subprocess, sys, numpy as np, io, wave
V, OUT = sys.argv[1], sys.argv[2]
SAMP={55:"G3",57:"A3",60:"C4",64:"E4",67:"G4",69:"A4",72:"C5",76:"E5",79:"G5",81:"A5"}
NAMES=["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"]
seq=[(55,"IV",0),(57,"IV",1),(59,"IV",2),(60,"IV",3),(62,"III",0),(64,"III",1),(66,"III",2),(67,"III",3),
     (69,"II",0),(71,"II",1),(72,"II",2),(74,"II",3),(76,"I",0),(78,"I",1),(79,"I",2)]
def note(m, cents=0, dur=0.6, gain=1.0):
    src=min(SAMP,key=lambda s:abs(s-m)); r=2**((m-src+cents/100)/12)
    raw=subprocess.run(["ffmpeg","-v","quiet","-i",V+SAMP[src]+".mp3","-af",f"asetrate={int(44100*r)},aresample=22050",
        "-ac","1","-f","s16le","-"],capture_output=True,check=True).stdout
    x=np.frombuffer(raw,np.int16).astype(float)/32768; n=int(dur*22050); x=x[:n]
    if len(x)<n: x=np.pad(x,(0,n-len(x)))
    f=int(0.03*22050); x[-f:]*=np.linspace(1,0,f); return x*gain
def wav(x,path):
    x=np.clip(x,-1,1); w=wave.open(path,"wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
    w.writeframes((x*32000).astype(np.int16).tobytes()); w.close()
exp=[{"midi":m,"name":NAMES[m%12]+str(m//12-1),"seconds":0.6,"measure":1+i//4,"string":s,"finger":f,"shift":False}
     for i,(m,s,f) in enumerate(seq)]
json.dump(exp,open(OUT+"/esperado.json","w"))
gap=np.zeros(int(0.05*22050))
good=np.concatenate([np.concatenate([note(m),gap]) for m,_,_ in seq])
rng=np.random.default_rng(1); bad=[]
for i,(m,s,f) in enumerate(seq):
    if i==10: continue                                   # nota esquecida (Dó5)
    c={3:-30,7:-28,11:-32}.get(i,0)                      # 3.º dedo sempre baixo
    if i==5: c=+45                                        # Mi4 desafinado alto
    mm=m+1 if i==13 else m                                # nota errada: Sol5 em vez de Fá#5
    bad.append(note(mm,c,dur=0.6*rng.uniform(0.6,1.5),gain=rng.uniform(0.4,1.0))); bad.append(gap)
bad=np.concatenate(bad); bad+=rng.normal(0,0.004,len(bad))
wav(good,OUT+"/violinista_bom.wav"); wav(bad,OUT+"/violinista_ruim.wav")
