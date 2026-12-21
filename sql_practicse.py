import difflib
teams = ["Network Team", "Identity & Access Team", "Workplace Hardware Team"]

print(difflib.get_close_matches("Network", teams, n=1, cutoff=0.5))
print(difflib.get_close_matches("Hardware", teams, n=1, cutoff=0.5))
print(difflib.get_close_matches("Pizza", teams, n=1, cutoff=0.5))
