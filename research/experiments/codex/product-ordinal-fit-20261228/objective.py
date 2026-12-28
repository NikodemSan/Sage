"""Phase-conditioned win and loss targets for a single scalar centipawn predictor.

The deployed net is unchanged. The material head indexes this training-only link.
"""
import torch

# Reproduced from the frozen calibration sample. [win crossover, temperature] cp.
CURVES=(
    (157.235, 37.937),
    (114.877, 30.341),
    (104.962, 32.522),
    (103.74, 40.922),
    (102.266, 53.154),
    (102.771, 67.532),
    (105.624, 83.277),
    (111.57, 101.22),
)
CACHE={}
def params(head):
    if head.device not in CACHE:
        CACHE[head.device]=torch.tensor(CURVES,device=head.device,dtype=torch.float32)
    return CACHE[head.device][head].unbind(-1)

def loss(pred,score,result,head):
    b,t=params(head)
    win=.95*torch.sigmoid((score-b)/t)+.05*result.clamp_min(0)
    lose=.95*torch.sigmoid((-score-b)/t)+.05*(-result).clamp_min(0)
    up=(pred-b)/t
    down=(-pred-b)/t
    # Factor t cancels the logit's inverse temperature in the score gradient.
    pos=torch.nn.functional.softplus(up)-up*win
    neg=torch.nn.functional.softplus(down)-down*lose
    proper=(pos+neg)*t/6400.
    conventional=(torch.sigmoid(pred/400.)-(.95*torch.sigmoid(score/400.)+.025*(result+1))).square()
    return (.75*proper+.25*conventional).mean()
