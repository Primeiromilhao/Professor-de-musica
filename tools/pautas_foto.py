"""Deteção de pautas e compassos, só numpy e Pillow: cinco linhas igualmente espaçadas, seguidas coluna a coluna."""
import sys, time
import numpy as np
DEP=False
CORTE=.78
from PIL import Image
def binario(im, largura=2200):
    g=im.convert("L"); e=largura/g.width; g=g.resize((largura,round(g.height*e)),Image.LANCZOS); a=np.asarray(g,np.float32)
    papel=np.asarray(g.resize((max(1,g.width//40),max(1,g.height//40)),Image.BOX).resize(g.size,Image.BILINEAR),np.float32)
    papel=np.maximum(papel,np.percentile(a,60)*.8)
    return a<papel*CORTE, e
def _corrida(c):
    z=np.flatnonzero(np.diff(np.concatenate(([0],c.astype(np.int8),[0])))); return int((z[1::2]-z[::2]).max()) if len(z) else 0
def _pente(m,g):
    """Por troço e altura: escuro nas 5 linhas menos escuro nos 4 espaços."""
    h=m.shape[0]; mx=np.max([np.roll(m,d,0) for d in (-1,0,1)],0)
    L=[np.roll(mx,-int(round(q*g)),0) for q in range(5)]; E=[np.roll(m,-int(round((q+.5)*g)),0) for q in range(4)]
    v=np.sort(L,0)[:4].mean(0)-.8*np.mean(E,0); v[h-int(4.5*g):]=-1; return v
def detetar(im):
    b,e=binario(im); h,w=b.shape; n=55; k=w//n; m=np.stack([b[:,q*k:(q+1)*k].mean(1) for q in range(n)],1).astype(np.float32)
    g=max(np.arange(9,32,.25),key=lambda g:np.sort(_pente(m,g),0)[-12:].mean()); S=_pente(m,g)
    D=S.copy(); V=np.zeros(S.shape,int)                         # caminho de melhor soma, a subir ou descer ate 2 px por troco
    for t in range(1,n):
        c=np.stack([np.roll(D[:,t-1],d) for d in range(-2,3)]); a=c.argmax(0); D[:,t]+=c.max(0); V[:,t]=a-2
    fim=D[:,-1].copy()/n; P=[]
    while True:
        y=int(fim.argmax())
        if fim[y]<max(.12,.45*(P[0][0] if P else 0)): break
        c=[y]
        for t in range(n-1,0,-1): c.append(int(np.clip(c[-1]-V[c[-1],t],0,h-1)))
        P.append((float(fim[y]),c[::-1])); fim[max(0,y-int(6*g)):y+int(6*g)]=-9
    out=[]; xs=np.arange(w)
    g0=g
    for nota,c in sorted(P,key=lambda p:np.mean(p[1])):
        def ajuste(v,d):                                       # espacamento e altura proprios desta pauta
            l=[m[np.clip(np.array(c)+d+int(round(q_*v)),0,h-1),np.arange(n)] for q_ in range(5)]; return float(np.mean(l))
        _,g,d=max((ajuste(v,d),v,d) for v in np.arange(g0*.94,g0*1.06,.05) for d in range(-3,4)); c=[y+d for y in c]
        base=np.interp(xs,np.arange(n)*k+k/2,np.convolve(np.pad(c,2,mode="edge"),np.ones(5)/5,"valid")); M=int(1.6*g); A=int(round(4*g))
        ys=np.round(base).astype(int)[None,:]+np.arange(-M,A+M+1)[:,None]; r=b[np.clip(ys,0,h-1),xs[None,:]]&(ys>=0)&(ys<h); t,f=M,M+A
        lin=np.sum([r[t+int(round(q*g))-2:t+int(round(q*g))+3].any(0) for q in range(5)],0)>=3
        lin=np.convolve(lin,np.ones(int(2*g)),"same")>1.5*g; q=np.flatnonzero(lin)
        if DEP: print('   pauta',nota,c[0],c[n//2],c[-1],len(q)/w)
        if len(q)<.4*w: continue
        x0,x1=int(q[0]),int(q[-1]); barras=[]
        for x in range(x0+int(2*g),min(w-1,x1+int(g))):
            j=slice(max(0,x-1),x+2)
            if r[t:f+1,j].any(1).mean()<.96: continue
            if r[t-int(.75*g):t-int(.28*g),j].any(1).mean()>.4 or r[f+int(.28*g):f+int(.75*g),j].any(1).mean()>.4: continue
            lados=[r[t:f+1,int(np.clip(x+o*v*g,0,w-1))].mean() for o in (-1,1) for v in (.4,.55,.7)]
            if x<x1-2*g and (max(lados)>.42 or any(sum(_corrida(r[t-int(g):f+int(g)+1,int(np.clip(x+o*v*g,0,w-1))])>=.5*g for v in (.3,.45,.6))>=2 for o in (-1,1))): continue
            if not barras or x-barras[-1]>2.2*g: barras.append(x)
        fim_=bool(barras) and x1-barras[-1]<2.5*g
        out.append({"linha":[float(v) for v in base[::20]],"topo":int(np.mean(c)),"esp":float(g),"x0":x0,"x1":x1,"barras":barras,"compassos":len(barras)+(not fim_),"nota":round(nota,2)})
    return out,0,(g,[o["nota"] for o in out],e)
def contar(im):
    """Três leituras com cortes diferentes; só vale a pauta e a barra vistas em duas. `firme` = as três iguais nessa pauta."""
    global CORTE
    R=[]
    for CORTE in (.76,.78,.80): R.append(detetar(im)[0])
    tudo=sorted((p for r in R for p in r),key=lambda p:p["topo"]); G=[]
    for p in tudo:
        if G and p["topo"]-G[-1][0]["topo"]<3*p["esp"]: G[-1].append(p)
        else: G.append([p])
    out=[]
    for grupo in G:
        if len(grupo)<2: continue
        g=grupo[0]["esp"]; b=sorted(x for p in grupo for x in p["barras"]); J=[]
        for x in b:
            if J and x-J[-1][0]<1.5*g: J[-1].append(x)
            else: J.append([x])
        barras=[int(np.median(j)) for j in J if len(j)>=2]; x1=int(np.median([p["x1"] for p in grupo])); fim=bool(barras) and x1-barras[-1]<2.5*g
        n=len(barras)+(not fim); out.append({**grupo[len(grupo)//2],"barras":barras,"x1":x1,"compassos":n,"firme":len(grupo)==3 and all(p["compassos"]==n for p in grupo)})
    return out
