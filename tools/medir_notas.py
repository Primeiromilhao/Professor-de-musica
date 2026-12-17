"""Mede na foto onde está cada cabeça de nota (x, degrau). Degrau 0 = linha de baixo (Mi4), 1 = espaço acima, ..."""
import numpy as np, cv2
from PIL import Image
import pautas_foto as pf
VER=False
LIMIAR_HASTE=.2
S=20                      # pixeis por espaco na tira direita
ACIMA,ABAIXO=9,7          # espacos de folga
def recortar_folha(im):
    """Captura de ecra: fica so com a folha de musica (a maior zona clara), sem barras nem botoes."""
    g=np.asarray(im.convert("L")); k=max(1,g.shape[1]//400); p=cv2.resize(g,(g.shape[1]//k,g.shape[0]//k),interpolation=cv2.INTER_AREA)
    if (p<70).mean()<.06: return im
    m=cv2.morphologyEx((p>150).astype(np.uint8),cv2.MORPH_CLOSE,np.ones((9,9),np.uint8)); n,_,e,_=cv2.connectedComponentsWithStats(m)
    if n<2: return im
    x,y,w,h,a=e[1+int(np.argmax(e[1:,4]))]
    return im.crop((x*k,y*k,(x+w)*k,(y+h)*k)) if a>.25*m.size and a<.97*m.size else im
def tiras(im):
    """Cada pauta direita e a escala fixa: (tira 0..1 escuro, barras em x, info)."""
    g=recortar_folha(im).convert("L"); P=pf.contar(g); L=2200; e=L/g.width
    G=np.asarray(g,np.float32)
    k=max(3,int(g.width/40)|1); fundo=cv2.GaussianBlur(cv2.dilate(cv2.resize(G,None,fx=.25,fy=.25,interpolation=cv2.INTER_AREA),np.ones((9,9))),(0,0),8)
    fundo=cv2.resize(fundo,(G.shape[1],G.shape[0])); N=np.clip(1-G/np.maximum(fundo,1),0,1); N=np.clip(N/max(.3,np.percentile(N,99)),0,1)
    out=[]
    for p in P:
        esp=p["esp"]; lin=np.array(p["linha"]); w=int(L/esp*S); xs=np.arange(w)*esp/S
        base=np.interp(xs,np.arange(len(lin))*20,lin); h=int((ACIMA+4+ABAIXO)*S); ys=(np.arange(h)/S-ACIMA)*esp
        mx=np.repeat((xs/e)[None],h,0).astype(np.float32); my=((base[None]+ys[:,None])/e).astype(np.float32)
        t=cv2.remap(N,mx,my,cv2.INTER_AREA if False else cv2.INTER_LINEAR,borderValue=0)
        X=(p["x0"]*S/esp,p["x1"]*S/esp); t=afinar(t); d,certa=cinco_linhas(t,*X)
        if d: t=afinar(np.roll(t,-d*S,0)); certa=certa and cinco_linhas(t,*X)==(0,True)
        out.append((t,[b*S/esp for b in p["barras"]],(p["x0"]*S/esp,p["x1"]*S/esp),{**p,"certa":certa}))
    return out
def cinco_linhas(t,x0,x1):
    """(espacos de desvio, ha certeza). Sao cinco linhas finas seguidas; nao ha sexta nem falta nenhuma."""
    z=cv2.GaussianBlur(t[:,max(0,int(x0)):int(x1)],(int(S)|1,1),0); q=int(.27*S); r=z-np.maximum(np.roll(z,q,0),np.roll(z,-q,0))   # traco fino: um travessao nao conta
    v=np.array([(r[int(ACIMA*S+k*S)-4:int(ACIMA*S+k*S)+5].max(0)>.05).mean() for k in range(-3,8)])
    o=sorted(((float(v[k:k+5].min()-max(v[k-1] if k else 0,v[k+5] if k<6 else 0)),k-3) for k in range(7)),reverse=True)
    if VER: print(np.round(v,2),o[:2])
    return o[0][1],bool(o[0][0]>.12)
def afinar(t):
    """Acerta altura e espacamento de cada troco pelas cinco linhas e nivela a tinta (zonas mais claras da foto)."""
    h,w=t.shape; n=max(2,w//(6*S)); c=np.linspace(0,w,n+1).astype(int); d=[]; g=[]; yy=np.arange(h)
    for a,b in zip(c[:-1],c[1:]):
        m=np.median(t[:,a:b],1); m=m if m.max()>.12 else t[:,a:b].mean(1); m=cv2.GaussianBlur(m.reshape(-1,1),(1,5),0).ravel()
        r=[(sum(np.interp((ACIMA+2)*S+k+(q-2)*S*f,yy,m) for q in range(5)),-abs(f-1),k,f) for f in np.arange(.94,1.0601,.01) for k in np.arange(-9,9.1,.5)]; _,_,k,f=max(r); d.append(k); g.append(f)
    f=float(np.median(g)); d=np.array([np.median(d[max(0,q-1):q+2]) for q in range(n)]); d=np.convolve(np.pad(d,1,mode="edge"),[.25,.5,.25],"valid")
    sh=np.interp(np.arange(w),(c[:-1]+c[1:])/2,d).astype(np.float32); cy=(ACIMA+2)*S
    mx,my=np.meshgrid(np.arange(w,dtype=np.float32),((np.arange(h)-cy)*f+cy).astype(np.float32)); t=cv2.remap(t,mx,my+sh[None],cv2.INTER_LINEAR)
    L=4*S; tinta=np.array([np.percentile(t[int(ACIMA*S-2*S):int((ACIMA+6)*S),max(0,x-L):x+L],98.5) for x in range(0,w,S)]); tinta=np.interp(np.arange(w),np.arange(0,w,S),tinta)
    return np.clip(t/np.maximum(tinta,.25),0,1)
def elipse(a=.62,b=.42,ang=-20):
    n=int(2*S); yy,xx=np.mgrid[-n:n+1,-n:n+1]/S; c,s=np.cos(np.radians(ang)),np.sin(np.radians(ang)); u,v=xx*c+yy*s,-xx*s+yy*c
    return np.hypot(u/a,v/b)
R=elipse()
DENTRO=(R<=1).astype(np.float32); DENTRO/=DENTRO.sum()
def haste(b):
    """Coluna escura continua de pelo menos 2,2 espacos que comeca na altura dada (para cima ou para baixo)."""
    k=int(2.2*S); m=b.astype(np.float32); cima=cv2.filter2D(m,-1,np.ones((k,1),np.float32)/k,anchor=(0,k-1),borderType=cv2.BORDER_CONSTANT); baixo=cv2.filter2D(m,-1,np.ones((k,1),np.float32)/k,anchor=(0,0),borderType=cv2.BORDER_CONSTANT); return cima,baixo
def corrida(b,y,x):
    l=b[min(max(y,0),b.shape[0]-1)]; a=c=x
    while a>0 and l[a-1]: a-=1
    while c<len(l)-1 and l[c+1]: c+=1
    return c-a+1 if l[x] else 0
def travessoes(b):
    """Barras grossas e compridas que unem as hastes."""
    u=b.astype(np.uint8); fino=cv2.erode(u,np.ones((int(.3*S),1),np.uint8)); tudo=np.zeros_like(u); n=int(1.9*S)
    for g in range(-28,29,4):
        k=np.zeros((2*n+1,2*n+1),np.uint8); a=np.radians(g); dx,dy=n/2*np.cos(a),n/2*np.sin(a)
        cv2.line(k,(int(round(n-dx)),int(round(n-dy))),(int(round(n+dx)),int(round(n+dy))),1,1); tudo|=cv2.morphologyEx(fino,cv2.MORPH_OPEN,k)
    return cv2.dilate(tudo,np.ones((int(.5*S),int(.3*S)),np.uint8))>0
def cabecas(t,x0,x1,corte=.78,h_min=.9):
    """Cabecas pretas com haste: [(x, degrau, nota, folga)]."""
    b=(t>.42); limpa=np.where(travessoes(b),0,t).astype(np.float32); cheio=cv2.filter2D(limpa,-1,DENTRO); cima,baixo=haste(cv2.dilate((t>LIMIAR_HASTE).astype(np.uint8),np.ones((1,3)))>0)
    h,w=t.shape; cand=[]
    y0=ACIMA*S+4*S
    mx=cv2.dilate(cheio,np.ones((int(.7*S),int(.9*S))))
    for y,x in zip(*np.where((cheio>=mx-1e-6)&(cheio>corte))):
        if not x0<x<x1: continue
        if min(corrida(b,y-int(.28*S),x),corrida(b,y+int(.28*S),x))>1.75*S: continue          # travessao, nao cabeca
        # haste a direita para cima ou a esquerda para baixo
        d=slice(min(w-1,int(x+.35*S)),int(x+.85*S)); e=slice(max(0,int(x-.85*S)),int(x-.35*S)+1)
        hc=cima[max(0,int(y-.1*S)),d]; hb=baixo[min(h-1,int(y+.1*S)),e]
        q=max(hc.max() if hc.size else 0,hb.max() if hb.size else 0)
        if q<h_min: continue
        cand.append((float(cheio[y,x]),int(x),int(y)))
    fim=[]
    for v,x,y in sorted(cand,reverse=True):
        if all(abs(x-a)>.75*S or abs(y-c)>.75*S for _,a,c in fim): fim.append((v,x,y))
    return sorted(((x,round(g) if g==g else None,round(v,2),round(float(g),2)) for v,x,y in fim for g in (altura_de(t,x,y),)),key=lambda q:(q[0],-y0 if q[3]!=q[3] else q[3]))
def restos(t,x0,x1,H):
    """Manchas que podem ser notas e nao foram contadas: havendo uma, o compasso fica em duvida."""
    return [(x,r,v) for x,r,v,g in cabecas(t,x0,x1,.84,.6) if all(abs(x-h[0])>.6*S or (h[3]==h[3] and g==g and abs(g-h[3])>1.2) for h in H)]
def altura_de(t,x,y):
    """Degrau medido; fora da pauta conta as linhas suplementares, como um musico."""
    topo,fundo=ACIMA*S,(ACIMA+4)*S; g=(fundo-y)/(S/2); h,w=t.shape
    # linhas da pauta mesmo ali ao lado: corrige a curva da folha nesse ponto
    zona=np.concatenate([t[:,max(0,int(x-3.5*S)):max(1,int(x-.9*S))],t[:,min(w-1,int(x+.9*S)):int(x+3.5*S)]],1); m=np.median(zona,1) if zona.size else np.zeros(h); yy=np.arange(h)
    r=[(sum(np.interp(topo+k+q*S,yy,m) for q in range(5))-.02*abs(k),k) for k in np.arange(-.3*S,.31*S,1)]; k0=max(r)[1]; topo+=k0; fundo+=k0; g=(fundo-y)/(S/2)
    if -1.45<g<9.45: return g
    s=-1 if g>8 else 1; ref=topo if g>8 else fundo; k=0; falhou=False
    lado=[t[:,max(0,int(x+a*S)):max(1,min(w,int(x+b*S)))] for a,b in ((-1.02,-.74),(.74,1.02))]; P=[q.mean(1) if q.size else np.zeros(h) for q in lado]
    while True:
        j=[int(round(ref+s*d)) for d in np.arange(.84*S,1.2*S)]; j=[q for q in j if 2<=q<h-2 and s*(q-y)<=.3*S]
        if not j: break
        melhor=(0,None)
        for p in P:                                            # um traco fino: escuro ali e claro por cima e por baixo
            for q in j:
                v=p[q-1:q+2].mean()-.5*(p[max(0,q-int(.4*S))]+p[min(h-1,q+int(.4*S))]); melhor=max(melhor,(float(v),q),key=lambda z:z[0])
        if melhor[0]<.14: break
        ref=melhor[1]; k+=1
    r=s*(y-ref)/(S/2)                                          # 0 = em cima da ultima linha; 1 = encostada a ela
    if k==0: return 9. if .6<r<1.35 and g>8 else -1. if .6<r<1.35 else float("nan")
    if r<.45: u=0
    elif .55<r<1.6: u=1
    else: return float("nan")                                  # falta ver uma linha: nao adivinha
    n=8+2*k+u if g>8 else -2*k-u; reta=g-.35 if g>8 else g+.1                # duas contas diferentes tem de dar o mesmo
    return float(n) if abs(reta-n)<=.55 else float("nan")
def brancas(t,x0,x1):
    """Cabeças brancas: buraco claro, pequeno e fechado, com tinta à volta. [(x, degrau medido)]"""
    out=[]
    for lim in (.3,.4,.5):
        n,_,e,c=cv2.connectedComponentsWithStats((t<lim).astype(np.uint8),connectivity=4)
        for k in range(1,n):
            x,y,w,h,a=e[k]; cx,cy=c[k]
            if not(x0<cx<x1 and .15*S<=w<=1.15*S and .12*S<=h<=.8*S and a>.03*S*S): continue
            out.append([cx,cy,a])
    g=[]
    for cx,cy,a in sorted(out,key=lambda q:-q[2]):
        for q in g:
            if abs(q[0]-cx)<.7*S and abs(q[1]-cy)<.6*S: q[3].append((cx,cy)); break
        else: g.append([cx,cy,a,[(cx,cy)]])
    r=[]
    for _,_,_,L in g:
        x=(min(p[0] for p in L)+max(p[0] for p in L))/2;y=(min(p[1] for p in L)+max(p[1] for p in L))/2
        # anel escuro em quase toda a volta
        an=[max(t[min(t.shape[0]-1,max(0,int(y+ry*S*np.sin(f)))),min(t.shape[1]-1,max(0,int(x+rx*S*np.cos(f))))] for rx,ry in((.45,.3),(.55,.38),(.65,.45),(.75,.5))) for f in np.arange(0,6.28,.4)]
        v=[altura_de(t,x,y+f*S) for f in (0,-.08,.08,-.14,.14)]; v=[q for q in v if q==q]; g=v[0] if v and max(v)-min(v)<.5 else float("nan")   # entre duas leituras possiveis: nao adivinha
        r.append((int(x),round(float(g),2),round(float(np.mean(np.array(an)>.42)),2)))
    return sorted((x,g) for x,g,anel in r if anel>.72 and g==g)
LET="CDEFGAB"
def degrau(n): return LET.index(n[0])+7*int(n[-1])-(LET.index("E")+28)
