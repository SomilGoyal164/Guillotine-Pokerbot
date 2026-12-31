'''
House bot "random": a random legal action every time, raises and sacrifices
included.
'''
import random

from pkbot import ActionRaise, ActionSacrifice, BaseBot, parse_args, run_bot


class RandomBot(BaseBot):
    def __init__(self):
        self.rng = random.Random()

    def get_move(self, game_info, state):
        kind = self.rng.choice(sorted(state.legal_actions, key=lambda c: c.__name__))
        if kind is ActionRaise:
            lo, hi = state.raise_bounds
            # Mostly small raises, sometimes all in.
            return ActionRaise(hi if self.rng.random() < 0.1 else self.rng.randint(lo, min(hi, lo * 3)))
        if kind is ActionSacrifice:
            return ActionSacrifice(self.rng.choice(state.my_hand))
        return kind()


if __name__ == '__main__':
    run_bot(RandomBot(), parse_args())
