"""Official-semantics harness. Solver sees ONLY observation text + step counters."""
import sys,os,json,time,tempfile
# Interpreter prints live rule conditions to fd 1: send fd 1 to /dev/null, keep our prints on a dup.
sys.stdout.flush(); _o=os.dup(1); _n=os.open(os.devnull,os.O_WRONLY); os.dup2(_n,1); sys.stdout=os.fdopen(_o,'w',buffering=1); _e=os.dup(2); os.dup2(_n,2); sys.stderr=os.fdopen(_e,'w',buffering=1)
R=os.path.abspath(os.environ.get('MARA_ROOT',os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','MARAProtocol')))
sys.path.insert(0,R)
_c=os.getcwd(); os.chdir(tempfile.mkdtemp())   # official code drops log files in cwd
import logging; logging.disable(logging.CRITICAL)
from python_examples.autumnbench.environment_interfaces import (MARACompositeAutumnChangeDetectionServicer as CD,
    MARACompositeAutumnPlanningServicer as PL, env_pb2, env_service_pb2 as es)
from python_examples.autumnbench.environment_interfaces_mfp import MARACompositeAutumnMFPServicer as MFP
logging.disable(logging.CRITICAL)
DATA=R+'/python_examples/autumnbench/example_benchmark'
LOG=tempfile.mkdtemp(); os.chdir(_c)
KIND={'cd':CD,'planning':PL,'mfp':MFP}
def run(world,task,solver,max_inter=300,max_steps=501,seed=0,stack=True):
    env=KIND[task]()
    cfg={"env_name":world,"stack_frames":str(stack).lower(),"skip_frames":"false","render_mode":"text",
         "logging_path":f"{LOG}/{os.getpid()}","seed":str(seed),"data_dir":DATA,"max_interaction_steps":str(max_inter)}
    env.Initialize(es.InitializeRequest(env_type=env_pb2.REACTIVE,config=cfg),{})
    obs=env.Reset(es.ResetRequest(),{}).initial_observation.text_data
    tot=0;n=0;tr=[];t0=time.time()
    while n<max_steps:
        a=solver.act(obs)
        if a is None: break
        r=env.Step(es.StepRequest(action=env_pb2.Action(text_data=a)),{})
        n+=1; tot+=r.reward; obs=r.observation.text_data; tr.append(a)
        if r.is_terminal: break
    return dict(world=world,task=task,reward=tot,steps=n,secs=round(time.time()-t0,1),final=obs if len(obs)<300 else obs[:120],actions=tr,info=getattr(solver,'info',{}))
