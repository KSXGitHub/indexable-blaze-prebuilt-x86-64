import sys
print("hello [" + ", ".join(f'"{argument}"' for argument in sys.argv[1:]) + "]")
