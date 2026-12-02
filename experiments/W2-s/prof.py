"""Kernel micro-benchmark on the synthetic source."""
import time, numpy as np
from voynich.solvers.lm_dense import build_dense
from voynich.solvers.homophonic import SolverConfig, solve, _Problem, _pos_delta, _table_delta
from voynich.solvers import calib
A="abcdefghijklmnopqrst"
rng=np.random.default_rng(408)
lm=build_dense(calib.markov_source(A,3,300000,rng),A,3,False)
plain=calib.markov_source(A,3,30000,rng)
k=calib.make_homophonic_key(plain,A,50,rng); ul=calib.add_nulls(calib.encipher(plain,k,rng),list(range(50,55)),0.1,rng)
p=_Problem(ul,lm,SolverConfig(spaces="none",nulls=True))
cls=p.init_cls(np.random.default_rng(1))
for f,name in [(lambda u,c: _pos_delta(u,c,cls,p.seq,p.kind,p.optr,p.opos,p.L,p.S,p.n,p.NULL),"pos"),(lambda u,c: _table_delta(u,c,cls,p.grams,p.gcounts,p.gptr,p.gidx,p.L,p.S,p.n),"table")]:
    f(0,1); t=time.perf_counter()
    for i in range(2000): f(i%50, (i*7)%20)
    print(name, 2000/(time.perf_counter()-t), "per s")
t=time.perf_counter(); p.lm_score(cls); print("full", time.perf_counter()-t)
for c in [SolverConfig(spaces="none",nulls=False,restarts=1,iters_per_unit=1000),SolverConfig(spaces="none",nulls=True,restarts=1,iters_per_unit=1000)]:
    t=time.perf_counter(); key=solve(ul,lm,c,1); print("solve", c.nulls, time.perf_counter()-t, key.restart_seconds)
from numba import njit
@njit
def bench(cls,grams,gcounts,gptr,gidx,L,S,n,reps):
    s=0.0
    for i in range(reps):
        s+=_table_delta(i%50,(i*7)%20,cls,grams,gcounts,gptr,gidx,L,S,n)
    return s
print("entries per unit", np.diff(p.gptr)[:50].mean(), "grams dtype", p.grams.dtype, p.grams.flags["C_CONTIGUOUS"], "L", p.L.dtype, p.L.shape)
bench(cls,p.grams,p.gcounts,p.gptr,p.gidx,p.L,p.S,p.n,10)
t=time.perf_counter(); bench(cls,p.grams,p.gcounts,p.gptr,p.gidx,p.L,p.S,p.n,20000); dt=time.perf_counter()-t
print("in-numba table deltas/s", 20000/dt)
