"""Local opponents for sensitivity tests. No access to private rival cards."""
from random import Random
from itertools import combinations
from eval7 import Card, evaluate
from pkbot import ActionCall, ActionCheck, ActionRaise, ActionFold, ActionKeep, ActionSacrifice
from guillotine_v7 import DECK, CARD, start, better_single, rank_in

# Enter, initial raise, three-bet, value, bluff, call margin, sizing, extra offer.
STYLES = {
    'tight':       (.63,.47,.08,.71,.08,.125,.62,.00),
    'aggressive':  (.91,.79,.23,.58,.50,.045,.97,.07),
    'passive':     (.99,.26,.05,.82,.03,-.145,.44,.04),
    'overbet':     (.83,.66,.15,.69,.33,.080,1.52,.02),
    'sacrifice':   (.85,.64,.14,.68,.27,.071,.75,.50),
    'catcher':     (.86,.61,.17,.70,.12,-.015,.68,.02),
    'balanced':    (.82,.65,.14,.64,.24,.073,.72,.03),
    'never_offer': (.85,.70,.16,.67,.26,.078,.81,-1.),
    'trap':        (.84,.59,.10,.72,.19,.042,.86,.08),
    'switch':      (.86,.57,.11,.68,.18,.05,.61,.04),
}
TRAIN = ('tight','aggressive','passive','overbet','sacrifice','active_offer','pressure')
HOLDOUT = ('v7','catcher','trap','switch','never_offer','balanced')


class Rival:
    def __init__(self, style):
        self.style = style
        self.rng = Random()

    def on_hand_start(self, info, s):
        pass

    def on_hand_end(self, info, s):
        pass

    def get_move(self, info, s):
        rng = self.rng
        style = self.style
        if style == 'switch':
            style = ('tight','aggressive','catcher','overbet')[(info.round_num-1)//125 % 4]
        enter, opening, three, value, bluff, margin, size, sac = STYLES[style]
        cost = s.cost_to_call
        def stay():
            return ActionCall() if cost else ActionCheck()
        def raise_to(target):
            if not s.can_act(ActionRaise):
                return stay()
            lo,hi = s.raise_bounds
            return ActionRaise(int(min(hi,max(lo,round(target)))))
        if not s.street_cards:
            q = start(*s.my_hand)[0]/1000
            raises = sum(e['action']=='raise' for e in s.history)
            if raises == 0:
                if q < opening*(.63 if s.is_bb else 1) or rng.random()<bluff*.14:
                    return raise_to(75 if s.is_bb else 52)
                return stay() if s.is_bb or q < enter else ActionFold()
            if s.opp_wager >= 950:
                return stay() if q<.019 or (style=='passive' and q<.095) else ActionFold()
            if raises==1:
                if q<three or rng.random()<.19*bluff:
                    return raise_to(s.opp_wager*3.1)
                return stay() if q<enter*.80 else ActionFold()
            if q<.009 or (raises==2 and (q<.038 or rng.random()<.17*bluff)):
                return raise_to(5000 if raises>=3 else s.opp_wager*2.22)
            return stay() if q<(.30 if raises==2 else .105)-margin*.7 else ActionFold()
        if s.phase == 'guillotine':
            if sac<0:
                return ActionKeep()
            solo, drop = better_single(s.my_hand,[CARD[c] for c in s.board])
            cut = evaluate([CARD[c] for c in s.board+s.my_hand if c!=s.doomed_card])
            return ActionSacrifice(drop) if solo > cut or rng.random()<sac else ActionKeep()
        board = [CARD[c] for c in s.board]
        v = evaluate(board+[CARD[c] for c in s.my_hand])
        dead = set(s.my_hand+s.board) | {s.cut_card,s.my_sacrificed_card,s.opp_sacrificed_card}
        deck = [CARD[c] for c in DECK if c not in dead]
        if s.opp_sacrificed_card:
            scores = [evaluate(board+[c]) for c in deck]
        else:
            scores = [evaluate(board+rng.sample(deck,2)) for _ in range(54)]
        strength = rank_in(sorted(scores),v)
        if s.street_cards<5:
            strength = .78*strength+.11
        pot = s.pot+cost
        if cost:
            if (strength > (.915 if s.street_cards==5 else .835) or
                    (style=='aggressive' and rng.random()<.086)) and s.my_wager==0:
                return raise_to(s.opp_wager+size*pot)
            hurdle = cost/pot+margin+(.16 if s.my_wager else .035)+min(.17,cost/12000)
            if style=='catcher' and cost>s.pot-cost:
                hurdle -= .075
            return stay() if strength>=hurdle else ActionFold()
        if style=='trap' and s.street_cards<5 and strength>.82 and rng.random()<.85:
            return ActionCheck()
        if strength>value or (strength<.42 and rng.random()<bluff):
            return raise_to(size*pot*rng.uniform(.86,1.14))
        return ActionCheck()


# Two stronger, adaptive variations give the search harder matchups.
# Leave unchanged V7 and distinct play styles for out-of-sample tests.
import guillotine_v7 as reference


class Adaptive(reference.MyBot):
    def __init__(self,style):
        super().__init__()
        self.style=style

    def get_move(self,info,s):
        choice=super().get_move(info,s)
        if self.style=='active_offer' and s.phase=='guillotine':
            if self.rng.random()<.42:
                _,drop = better_single(s.my_hand,[CARD[c] for c in s.board])
                return ActionSacrifice(drop)
        if self.style=='pressure' and s.phase=='bet' and s.street_cards in (4,5):
            if isinstance(choice,ActionRaise) and not s.cost_to_call:
                lo,hi = s.raise_bounds
                return ActionRaise(min(hi,max(choice.amount,round(s.pot*1.42))))
        return choice


def rival_for(style):
    if style=='v7':
        return reference.MyBot()
    if style in ('active_offer','pressure'):
        return Adaptive(style)
    if style not in STYLES:
        raise ValueError(style)
    return Rival(style)
