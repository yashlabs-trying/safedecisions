"""Phase44 greedy diagnostic adapter: fix dropped legal clicks in exploration; selection hypothesis tested locally."""
from __future__ import annotations
import re
from phase43.adapter import Phase43AdapterServicer
from phase37.grid import GridAction
from generated.mara import mara_agent_pb2 as agent_pb2
from generated.mara import mara_environment_pb2 as env_pb2
class Phase44AdapterServicer(Phase43AdapterServicer):
    def _emit(self,ga,names):
        if ga.kind=='click':
            if self.current_grid is not None:
                rr=min(max(ga.row or 0,0),self.current_grid.height-1); cc=min(max(ga.col or 0,0),self.current_grid.width-1); ga=GridAction.click(rr,cc)
            txt=f'click {ga.col} {ga.row}'
            legal=any(re.match(r'^click \[(\d+)-(\d+)\] \[(\d+)-(\d+)\]$',n) and int(m.group(1))<=ga.col<=int(m.group(2)) and int(m.group(3))<=ga.row<=int(m.group(4)) for n in names for m in [re.match(r'^click \[(\d+)-(\d+)\] \[(\d+)-(\d+)\]$',n)] if m) or txt in names
            if not legal:
                cl=next((n for n in names if n.startswith('click')),None)
                if cl is None:
                    self._unknown('no_click_available',{'names':names}); raise Exception('no_click')
                txt=cl
        else:
            txt=ga.to_runner(self.current_grid) if self.current_grid else ga.text
            if ga.kind.startswith('move_') and txt not in names and ga.kind[5:] in names: txt=ga.kind[5:]
            elif txt not in names:
                if 'noop' in names: txt='noop'
                elif 'quit' in names: txt='quit'
        self.pending_action=GridAction.from_runner(txt,self.current_grid) if txt!='go-to-test' else GridAction.protocol('go_to_test','go-to-test')
        self._log('interactive_action',internal_kind=ga.kind,row=ga.row,col=ga.col,runner_text=txt,names=names)
        return agent_pb2.ActResponse(action=env_pb2.Action(text_data=txt))
