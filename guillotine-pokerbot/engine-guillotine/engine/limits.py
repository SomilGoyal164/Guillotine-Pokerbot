'''
Time limits, the same numbers as the server (contracts/bot-view.md, Timing;
contracts/queue.md, `limits`). Memory, CPU and process limits are the
sandbox's (S2); locally they aren't enforced.
'''
from dataclasses import dataclass

PROTOCOL = 2   # 2: Guillotine Hold'em (1 was Blood Sacrifice)
MAX_LINE = 4096    # bytes in one bot reply, newline not counted
BYE_EXIT_S = 1.0   # a bot has this long to exit after `bye`
SEND_TIMEOUT_S = 5  # a bot that stops reading this long counts as disconnected


@dataclass(frozen=True)
class Limits:
    per_action_ms: int = 2000
    bank_ms: int = 30000
    startup_ms: int = 10000
    output_bytes: int = 524288   # each bot's captured stdout and stderr

    def hello(self):
        return {'per_action_ms': self.per_action_ms, 'bank_ms': self.bank_ms, 'startup_ms': self.startup_ms}
