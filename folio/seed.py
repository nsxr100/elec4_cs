"""Fictional teaching accounts and reviewed Python MCQs for local demonstrations."""
from datetime import datetime, timezone
INSTRUCTOR = '11111111-1111-4111-8111-111111111111'
CHAIR = '22222222-2222-4222-8222-222222222222'
OTHER = '33333333-3333-4333-8333-333333333333'
TOPICS = ['Python fundamentals', 'Functions & modules', 'Collections & OOP']

# (prompt, correct option, distractors, explanation); correct answer positions rotate.
BANK = {
('Python fundamentals','easy'): [
('Which type represents True or False?', 'bool', ['str','float','list'], 'bool represents Boolean values.'),
('What does len("Python") return?', '6', ['5','7','0'], 'The string contains six characters.'),
('Which operator tests equality?', '==', ['=','!=','+='], '== compares values; = assigns a value.'),
('What is 7 // 2?', '3', ['3.5','4','1'], 'Floor division returns the floor of the quotient.'),
],
('Python fundamentals','medium'): [
('What is the value of bool("")?', 'False', ['True','None','An exception'], 'An empty string is falsy.'),
('What does "python"[1:4] produce?', 'yth', ['pyt','ytho','tho'], 'The slice includes indices 1, 2 and 3.'),
('What does list(range(2, 8, 2)) produce?', '[2, 4, 6]', ['[2, 4, 6, 8]','[0, 2, 4, 6]','[2, 3, 4, 5, 6, 7]'], 'The stop value 8 is excluded.'),
('Which expression is True?', '0 == False', ['0 is None','bool([])','3 < 2'], 'False compares equal to the integer zero.'),
],
('Python fundamentals','hard'): [
('What is -7 // 2?', '-4', ['-3','-3.5','4'], 'Floor division rounds toward negative infinity.'),
('What does 2 ** 3 ** 2 evaluate to?', '512', ['64','36','256'], 'Exponentiation associates right to left: 2 ** (3 ** 2).'),
('What is the result of 0 or 5?', '5', ['True','False','0'], 'or returns an operand; it returns 5 because 0 is falsy.'),
('What does "ab" * 3 produce?', 'ababab', ['ab3','aaabbb','An exception'], 'String multiplication repeats the whole string.'),
],
('Functions & modules','easy'): [
('Which keyword defines a function?', 'def', ['function','func','define'], 'Python defines functions with def.'),
('Which statement returns a value from a function?', 'return', ['print','yield from print','send'], 'return exits the function and supplies its result.'),
('Which statement imports the math module?', 'import math', ['include math','using math','require math'], 'import loads a Python module.'),
('What does a function return without an explicit return value?', 'None', ['0','False','An empty string'], 'Functions implicitly return None.'),
],
('Functions & modules','medium'): [
('For def greet(name="Guest"), what argument is used by greet()?', 'Guest', ['None','name','An exception'], 'The default argument is used when no value is supplied.'),
('Which call uses a keyword argument?', 'greet(name="Ana")', ['greet("Ana")','greet["Ana"]','greet.name("Ana")'], 'A keyword argument uses the parameter name.'),
('What does *args collect in a function definition?', 'Extra positional arguments', ['Only keyword arguments','Global variables','Imported modules'], '*args collects positional arguments into a tuple.'),
('Why use if __name__ == "__main__"?', 'To run entry-point code only when the file is executed directly', ['To make all variables global','To import every module','To hide syntax errors'], 'Imported modules have their module name instead of __main__.'),
],
('Functions & modules','hard'): [
('Why can a mutable default argument cause unexpected shared state?', 'The default object is created once when the function is defined', ['A new object is created for every call','All local variables are global','Python forbids list arguments'], 'Successive calls can reuse the same default list.'),
('Which exception occurs when recursion exceeds the interpreter limit?', 'RecursionError', ['SyntaxError','KeyError','ImportError'], 'Python limits recursive call depth.'),
('What does a closure retain?', 'Access to names from an enclosing function scope', ['A copy of the whole hard drive','Only built-in names','Only command-line arguments'], 'A nested function can retain references to enclosing names.'),
('Which statement assigns to a variable in the nearest enclosing function scope?', 'nonlocal x', ['global x','local x','import x'], 'nonlocal targets an existing binding in an enclosing function.'),
],
('Collections & OOP','easy'): [
('Which collection stores unique elements?', 'set', ['list','tuple','str'], 'Sets contain distinct elements.'),
('Which method adds an item to a list?', 'append', ['additem','push_back','insert_end'], 'list.append adds one item at the end.'),
('Which method initializes a new instance?', '__init__', ['__start__','__newclass__','main'], '__init__ initializes an instance after its creation.'),
('What does a dictionary associate with each key?', 'A value', ['Only an integer index','A module','A class definition only'], 'Dictionaries map keys to values.'),
],
('Collections & OOP','medium'): [
('What is len({1, 1, 2})?', '2', ['3','1','An exception'], 'The duplicate 1 appears only once in the set.'),
('Which collection is immutable?', 'tuple', ['list','dict','set'], 'Tuple elements cannot be reassigned.'),
('What does super() help a child class do?', 'Access methods through the method resolution order', ['Delete its parent','Make every attribute public','Prevent all overriding'], 'super delegates to the next class in the method resolution order.'),
('Which exception is raised by an absent dictionary key accessed with d[key]?', 'KeyError', ['IndexError','TypeError','NameError'], 'Bracket access raises KeyError for a missing key.'),
],
('Collections & OOP','hard'): [
('If b = a for a list, what is b?', 'Another reference to the same list', ['Always a deep copy','A tuple','An unrelated empty list'], 'Assignment copies the reference, not the list.'),
('Why can a tuple containing a list be unhashable?', 'Its nested list is unhashable', ['Every tuple is unhashable','It has too many values','It is empty'], 'All elements must be hashable for a tuple to be hashable.'),
('What is method overriding?', 'A child class defines its own implementation of an inherited method', ['Two variables share a name','A function always returns twice','A module imports itself'], 'The child supplies different behavior through the same method name.'),
('What does a shallow list copy do with nested mutable objects?', 'Keeps references to the same nested objects', ['Recursively clones all nested objects','Turns them into strings','Deletes them'], 'Only the outer list is copied; nested objects are shared.'),
]}

def seed_records(owner=INSTRUCTOR):
    rows = []
    for (topic, difficulty), entries in BANK.items():
        for prompt, answer, distractors, explanation in entries:
            index = len(rows) % 4
            options = distractors.copy()
            options.insert(index, answer)
            rows.append({'id': f'a0000000-0000-4000-8000-{len(rows)+1:012d}', 'owner_id': owner, 'topic': topic,
                         'difficulty': difficulty, 'prompt': prompt, 'options': options, 'correct': index,
                         'explanation': explanation, 'active': True, 'created_at': datetime.now(timezone.utc).isoformat()})
    return rows

DEFAULT_SPEC = [{'topic': topic, 'easy': 2, 'medium': 1, 'hard': 1} for topic in TOPICS]
