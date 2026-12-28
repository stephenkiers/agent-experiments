# 0008 One concern per module, files kept short

Each source file does one job that its name states. About 300 lines is the guide for a source file.
One that grows past that is split by concern, not by size. The guide is the spirit, not a law: a
file may be longer when splitting it would make the code worse, and it says why at the top.
