from wallmux import *
def track(lag):
    data=json.load(open('events.json'))['wall']
    y=np.zeros(6*SR)
    rng=np.random.default_rng(43)
    def note(frame,hz,vol,kind):
        i=frame*800
        t=np.arange(min(len(y)-i,int(SR*1.4)))/SR
        p=np.pi*2*t
        noise=rng.normal(size=len(t))
        if kind=='wood':z=(np.sin(p*hz)+.35*np.sin(p*hz*2.01)+.22*np.sin(p*hz*4.22)*np.exp(-20*t))*np.exp(-9*t)+noise*.24*np.exp(-170*t)
        elif kind=='drum':z=np.sin(p*58+13*(1-np.exp(-52*t)))*np.exp(-10*t)+.22*noise*np.exp(-60*t)
        else:z=np.sin(p*hz)*np.exp(-4*t)+.26*noise*np.exp(-10*t)+np.sin(p*60+14*(1-np.exp(-82*t)))*np.exp(-4*t)
        y[i:i+len(t)]+=vol*z*np.minimum(1,t*1500)
    for i,f in enumerate(data):
        note(f,293.665*2**([0,7,4,9,12,16,14,12,9,7,9,12,14,16,19][i]/12),.51,'wood')
    for i,f in enumerate([0,33,61,91,120,155,196,224,254]):
        note(f,60,.30,'drum')
        note(f,146.83*2**([0,0,-5,-5,-3,-3,0,4,7][i]/12),.33,'wood')
    note(294+lag,146.83,.84,'boom')
    for i in [0,1,2]: note(294+lag+i*4,293.665*2**([0,7,12][i]/12),.48,'wood')
    return np.tanh(y*1.7)*np.minimum(1,np.arange(len(y))[::-1]/5200)
for k in sys.argv[1:]:export(k,track(16 if k=='pause' else 0),360)
