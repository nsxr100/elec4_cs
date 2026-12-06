-- Optional fictional Python teaching bank. Replace the account email below.
-- Run AFTER schema.sql and after the instructor has registered through the app.
do $$
declare owner uuid;
begin
  select id into owner from public.folio_profiles where email=lower('REPLACE_WITH_INSTRUCTOR_EMAIL');
  if owner is null then raise exception 'Register the instructor and replace the email first.'; end if;
  insert into public.folio_questions(owner_id,topic,difficulty,prompt,options,correct,explanation,active) values
(owner,'Python fundamentals','easy','Which type represents True or False?','["bool", "str", "float", "list"]'::jsonb,0,'bool represents Boolean values.',true),
(owner,'Python fundamentals','easy','What does len("Python") return?','["5", "6", "7", "0"]'::jsonb,1,'The string contains six characters.',true),
(owner,'Python fundamentals','easy','Which operator tests equality?','["=", "!=", "==", "+="]'::jsonb,2,'== compares values; = assigns a value.',true),
(owner,'Python fundamentals','easy','What is 7 // 2?','["3.5", "4", "1", "3"]'::jsonb,3,'Floor division returns the floor of the quotient.',true),
(owner,'Python fundamentals','medium','What is the value of bool("")?','["False", "True", "None", "An exception"]'::jsonb,0,'An empty string is falsy.',true),
(owner,'Python fundamentals','medium','What does "python"[1:4] produce?','["pyt", "yth", "ytho", "tho"]'::jsonb,1,'The slice includes indices 1, 2 and 3.',true),
(owner,'Python fundamentals','medium','What does list(range(2, 8, 2)) produce?','["[2, 4, 6, 8]", "[0, 2, 4, 6]", "[2, 4, 6]", "[2, 3, 4, 5, 6, 7]"]'::jsonb,2,'The stop value 8 is excluded.',true),
(owner,'Python fundamentals','medium','Which expression is True?','["0 is None", "bool([])", "3 < 2", "0 == False"]'::jsonb,3,'False compares equal to the integer zero.',true),
(owner,'Python fundamentals','hard','What is -7 // 2?','["-4", "-3", "-3.5", "4"]'::jsonb,0,'Floor division rounds toward negative infinity.',true),
(owner,'Python fundamentals','hard','What does 2 ** 3 ** 2 evaluate to?','["64", "512", "36", "256"]'::jsonb,1,'Exponentiation associates right to left: 2 ** (3 ** 2).',true),
(owner,'Python fundamentals','hard','What is the result of 0 or 5?','["True", "False", "5", "0"]'::jsonb,2,'or returns an operand; it returns 5 because 0 is falsy.',true),
(owner,'Python fundamentals','hard','What does "ab" * 3 produce?','["ab3", "aaabbb", "An exception", "ababab"]'::jsonb,3,'String multiplication repeats the whole string.',true),
(owner,'Functions & modules','easy','Which keyword defines a function?','["def", "function", "func", "define"]'::jsonb,0,'Python defines functions with def.',true),
(owner,'Functions & modules','easy','Which statement returns a value from a function?','["print", "return", "yield from print", "send"]'::jsonb,1,'return exits the function and supplies its result.',true),
(owner,'Functions & modules','easy','Which statement imports the math module?','["include math", "using math", "import math", "require math"]'::jsonb,2,'import loads a Python module.',true),
(owner,'Functions & modules','easy','What does a function return without an explicit return value?','["0", "False", "An empty string", "None"]'::jsonb,3,'Functions implicitly return None.',true),
(owner,'Functions & modules','medium','For def greet(name="Guest"), what argument is used by greet()?','["Guest", "None", "name", "An exception"]'::jsonb,0,'The default argument is used when no value is supplied.',true),
(owner,'Functions & modules','medium','Which call uses a keyword argument?','["greet(\"Ana\")", "greet(name=\"Ana\")", "greet[\"Ana\"]", "greet.name(\"Ana\")"]'::jsonb,1,'A keyword argument uses the parameter name.',true),
(owner,'Functions & modules','medium','What does *args collect in a function definition?','["Only keyword arguments", "Global variables", "Extra positional arguments", "Imported modules"]'::jsonb,2,'*args collects positional arguments into a tuple.',true),
(owner,'Functions & modules','medium','Why use if __name__ == "__main__"?','["To make all variables global", "To import every module", "To hide syntax errors", "To run entry-point code only when the file is executed directly"]'::jsonb,3,'Imported modules have their module name instead of __main__.',true),
(owner,'Functions & modules','hard','Why can a mutable default argument cause unexpected shared state?','["The default object is created once when the function is defined", "A new object is created for every call", "All local variables are global", "Python forbids list arguments"]'::jsonb,0,'Successive calls can reuse the same default list.',true),
(owner,'Functions & modules','hard','Which exception occurs when recursion exceeds the interpreter limit?','["SyntaxError", "RecursionError", "KeyError", "ImportError"]'::jsonb,1,'Python limits recursive call depth.',true),
(owner,'Functions & modules','hard','What does a closure retain?','["A copy of the whole hard drive", "Only built-in names", "Access to names from an enclosing function scope", "Only command-line arguments"]'::jsonb,2,'A nested function can retain references to enclosing names.',true),
(owner,'Functions & modules','hard','Which statement assigns to a variable in the nearest enclosing function scope?','["global x", "local x", "import x", "nonlocal x"]'::jsonb,3,'nonlocal targets an existing binding in an enclosing function.',true),
(owner,'Collections & OOP','easy','Which collection stores unique elements?','["set", "list", "tuple", "str"]'::jsonb,0,'Sets contain distinct elements.',true),
(owner,'Collections & OOP','easy','Which method adds an item to a list?','["additem", "append", "push_back", "insert_end"]'::jsonb,1,'list.append adds one item at the end.',true),
(owner,'Collections & OOP','easy','Which method initializes a new instance?','["__start__", "__newclass__", "__init__", "main"]'::jsonb,2,'__init__ initializes an instance after its creation.',true),
(owner,'Collections & OOP','easy','What does a dictionary associate with each key?','["Only an integer index", "A module", "A class definition only", "A value"]'::jsonb,3,'Dictionaries map keys to values.',true),
(owner,'Collections & OOP','medium','What is len({1, 1, 2})?','["2", "3", "1", "An exception"]'::jsonb,0,'The duplicate 1 appears only once in the set.',true),
(owner,'Collections & OOP','medium','Which collection is immutable?','["list", "tuple", "dict", "set"]'::jsonb,1,'Tuple elements cannot be reassigned.',true),
(owner,'Collections & OOP','medium','What does super() help a child class do?','["Delete its parent", "Make every attribute public", "Access methods through the method resolution order", "Prevent all overriding"]'::jsonb,2,'super delegates to the next class in the method resolution order.',true),
(owner,'Collections & OOP','medium','Which exception is raised by an absent dictionary key accessed with d[key]?','["IndexError", "TypeError", "NameError", "KeyError"]'::jsonb,3,'Bracket access raises KeyError for a missing key.',true),
(owner,'Collections & OOP','hard','If b = a for a list, what is b?','["Another reference to the same list", "Always a deep copy", "A tuple", "An unrelated empty list"]'::jsonb,0,'Assignment copies the reference, not the list.',true),
(owner,'Collections & OOP','hard','Why can a tuple containing a list be unhashable?','["Every tuple is unhashable", "Its nested list is unhashable", "It has too many values", "It is empty"]'::jsonb,1,'All elements must be hashable for a tuple to be hashable.',true),
(owner,'Collections & OOP','hard','What is method overriding?','["Two variables share a name", "A function always returns twice", "A child class defines its own implementation of an inherited method", "A module imports itself"]'::jsonb,2,'The child supplies different behavior through the same method name.',true),
(owner,'Collections & OOP','hard','What does a shallow list copy do with nested mutable objects?','["Recursively clones all nested objects", "Turns them into strings", "Deletes them", "Keeps references to the same nested objects"]'::jsonb,3,'Only the outer list is copied; nested objects are shared.',true) on conflict do nothing;
  if not exists(select 1 from public.folio_blueprints where owner_id=owner and title='Python essentials') then
    insert into public.folio_blueprints(owner_id,title,description,specification) values(owner,'Python essentials','A balanced 12-item check of the core concepts.',
'[{"topic": "Python fundamentals", "easy": 2, "medium": 1, "hard": 1}, {"topic": "Functions & modules", "easy": 2, "medium": 1, "hard": 1}, {"topic": "Collections & OOP", "easy": 2, "medium": 1, "hard": 1}]'::jsonb);
  end if;
end; $$;
