#!/bin/zsh -l
cd "${0:A:h}"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
python3 testpaket/runde.py probelauf
echo
read "?Fertig. Mit der Eingabetaste schließen."
