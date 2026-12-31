'''
The class your bot extends.
'''
from .actions import ActionCall, ActionCheck, ActionFold, ActionKeep, ActionRaise, ActionSacrifice
from .states import GameInfo, PokerState

Action = ActionFold | ActionCall | ActionCheck | ActionRaise | ActionKeep | ActionSacrifice


class BaseBot:
    '''
    Override get_move; on_hand_start and on_hand_end are optional. An
    exception in any of them is printed and the match goes on (in get_move
    the engine then plays check, else fold, or keep).
    '''

    def on_hand_start(self, game_info: GameInfo, current_state: PokerState) -> None:
        '''
        Called at the start of every hand, after the blinds and your hole cards.
        '''

    def on_hand_end(self, game_info: GameInfo, current_state: PokerState) -> None:
        '''
        Called at the end of every hand, after the chips move.
        current_state.payoff is what you won or lost.
        '''

    def get_move(self, game_info: GameInfo, current_state: PokerState) -> Action:
        '''
        Called every time your bot must act: return one of
        current_state.legal_actions. In the guillotine phase that is ActionKeep()
        or ActionSacrifice(card), card one of current_state.my_hand.
        '''
        raise NotImplementedError('get_move')
