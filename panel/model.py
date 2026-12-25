"""A small masked model of the grid.

It learns, from thousands of interviews, to fill in an answer that is hidden from it by looking at the other nineteen. Afterwards
each answer of a new interview is hidden in turn. People are fairly predictable, so a real interview gets a moderate surprise.
Somebody who clicks at random gets a large one.
"""

import numpy as np
import torch
from torch import nn

QUESTIONS, ANSWERS, MARKETS = 20, 5, 3


class Masked(nn.Module):
    def __init__(self, width: int = 128):
        super().__init__()
        self.one = nn.Linear(QUESTIONS * (ANSWERS + 1) + MARKETS, width)
        self.two = nn.Linear(width, width)
        self.out = nn.Linear(width, QUESTIONS * ANSWERS)

    def forward(self, grid: torch.Tensor, market: torch.Tensor) -> torch.Tensor:
        """`grid` holds 0 to 4, or -1 for hidden and not asked. The sixth place of the one-hot code stands for that."""
        code = nn.functional.one_hot(torch.where(grid < 0, ANSWERS, grid), ANSWERS + 1).flatten(1).float()
        x = torch.cat([code, nn.functional.one_hot(market, MARKETS).float()], 1)
        x = torch.relu(self.one(x))
        x = x + torch.relu(self.two(x))
        return self.out(x).view(-1, QUESTIONS, ANSWERS)


def train(grid: np.ndarray, market: np.ndarray, steps: int = 6000, batch: int = 512, seed: int = 7) -> Masked:
    torch.manual_seed(seed)
    torch.set_num_threads(2)
    g, m = torch.tensor(grid), torch.tensor(market)
    model = Masked()
    best = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=0.01)
    plan = torch.optim.lr_scheduler.OneCycleLR(best, max_lr=4e-3, total_steps=steps)
    for _ in range(steps):
        pick = torch.randint(len(g), (batch,))
        x, y = g[pick].clone(), g[pick]
        hide = torch.rand(x.shape) < torch.rand(batch, 1) * 0.6 + 0.05
        x[hide] = -1
        target = torch.where(hide, y, -1)
        loss = nn.functional.cross_entropy(model(x, m[pick]).flatten(0, 1), target.flatten(), ignore_index=-1)
        best.zero_grad()
        loss.backward()
        best.step()
        plan.step()
    return model.eval()


@torch.no_grad()
def surprise(model: Masked, grid: np.ndarray, market: np.ndarray) -> np.ndarray:
    """Bits per answer, one row per interview and one column per question. Not asked gives nan."""
    g, m = torch.tensor(grid), torch.tensor(market)
    found = np.full(grid.shape, np.nan)
    for q in range(QUESTIONS):
        hidden = g.clone()
        hidden[:, q] = -1
        chance = torch.log_softmax(model(hidden, m)[:, q], 1)
        asked = g[:, q] >= 0
        found[asked.numpy(), q] = -(chance[asked, g[asked, q]] / np.log(2)).numpy()
    return found
