'''
Local defaults for ./dealer. Command line flags override these.
'''
HANDS = 1000          # hands per match in `play` (the server plays 1000)
LOG_FOLDER = './logs'
SEED = None           # None: a new random seed each match (printed, so you can replay it)

# Which seat is yours in `read` and `stats`: the seat whose name is one of
# these. Local logs name a bot after its file (my_bot); add your name on the
# site to find yourself in downloaded logs.
MY_NAMES = ['my_bot']
