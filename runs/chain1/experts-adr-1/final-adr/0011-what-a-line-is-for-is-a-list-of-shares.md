# 0011 What a line is for is a list of shares, and each choice is recorded

A line has a list of shares, each for one person or one project, with its amount. It has none, one
for the whole amount, or several from a split. The shares in force add up to the line's amount, or
there are none. The code keeps this, not the schema: every writer locks the line, then replaces all
its shares in one unit of work through one function. The one other writer is restore, which puts
rows back as they were and checks, before committing, that the shares in force still add up. Shares keep their amounts when something is
returned. Unassigned money is what is left of a line after its returns, less what is left of its
shares. Replacing shares retires the old ones and places the line's returns again.

Each choice of what a line is for, including "nobody", is recorded with who made it: a person, or a
rule and which one. A split is recorded with its method, its values in order, and why a part was
given something left over after rounding down. A person's choice equal to the last one a person made writes nothing; choices
are compared, not the amounts they come to. A person's choice equal to what a rule did is recorded, so
that the line is theirs.

A rule only assigns a line that has no share. So it never touches a line that is for somebody, and it
may assign one that a person made for nobody: "nobody" leaves the line open again.
