# Removes only what the lab itself created inside WSL (all regenerable).
rm -rf "$HOME/blood-lab/out" "$HOME/blood-lab/scratch" "$HOME/blood-lab/src" "$HOME/.cache/blood"
du -sh "$HOME/blood-lab" 2>/dev/null
