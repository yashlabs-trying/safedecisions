"""Legal-action grammar over compact public action codes; token-level constrained decoding."""
from __future__ import annotations
import json,re
from phase57.adapter import ALPHA,to_official,parse_action
def grid_dims(obs):
    idxs=[m.start() for m in re.finditer(r'\[\[',obs)]
    for i in reversed(idxs):
        try:
            rows,_=json.JSONDecoder().raw_decode(obs[i:])
            if isinstance(rows,list) and rows and isinstance(rows[0],list): return len(rows),len(rows[0])
        except Exception: pass
    raise ValueError('grid dims not found')
def allowed_codes(phase,height,width):
    codes=['l','r','u','d','n','q']
    if phase=='interactive': codes.append('g')
    for r in range(height):
        for c in range(width): codes.append('c'+ALPHA[c]+ALPHA[r])
    # deterministic order; validate every code maps to official text and parser accepts
    for code in codes:
        off=to_official(code); assert off is not None,code
    return codes
class Grammar:
    def __init__(self,tokenizer,phase,height,width):
        self.tok=tokenizer; self.phase=phase; self.height=height; self.width=width; self.codes=allowed_codes(phase,height,width)
        self.root={}; self.token_to_codes={}
        for code in self.codes:
            ids=tokenizer(code,add_special_tokens=False).input_ids
            node=self.root
            for tid in ids: node=node.setdefault(tid,{})
            node['_end']=True
        self.eos=tokenizer.eos_token_id
    def _node(self,ids):
        node=self.root
        for tid in ids:
            if not isinstance(node,dict) or tid not in node: return None
            node=node[tid]
        return node
    def allowed_ids(self,generated_ids):
        node=self._node(generated_ids)
        if node is None: return []
        out=[tid for tid in node if isinstance(tid,int)]
        if node.get('_end'): out.append(self.eos)
        return out
    def complete(self,ids):
        node=self._node(ids); return bool(node and node.get('_end'))
    def matches(self,generated_ids):
        # returns list of code strings whose tokenization exactly equals generated_ids (before eos)
        return [c for c in self.codes if self.tok(c,add_special_tokens=False).input_ids==list(generated_ids)]
class ConstrainedLogitsProcessor:
    def __init__(self,grammar,prompt_len):
        self.g=grammar; self.p=prompt_len
    def __call__(self,input_ids,scores):
        import torch
        ids=tuple(int(x) for x in input_ids[0,self.p:].tolist())
        allowed=self.g.allowed_ids(ids)
        mask=torch.full_like(scores,float('-inf'))
        if not allowed: mask[:, self.g.eos]=0
        else:
            for tid in allowed: mask[:,tid]=0
        return scores+mask
def constrain_scores_for_prefix(grammar,prefix_ids,vocab_size,device):
    """Return logits mask (1D bool allowed) for an explicit generated-token prefix."""
    import torch
    allowed=grammar.allowed_ids(tuple(int(x) for x in prefix_ids))
    mask=torch.full((vocab_size,),float('-inf'),device=device)
    if not allowed: mask[grammar.eos]=0
    else: mask[allowed]=0
    return mask
