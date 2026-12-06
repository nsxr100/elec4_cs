"""First-pass comparison baseline generated during the requirements update."""
import random


def generate(questions, count):
    return random.choices(questions, k=count)
