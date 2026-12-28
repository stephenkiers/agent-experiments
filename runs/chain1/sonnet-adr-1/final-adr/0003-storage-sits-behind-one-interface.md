# 0003 Storage sits behind one interface

All reading and writing of stored data goes through one storage interface, in one folder. No SQL
and no database client appears anywhere else. The logic can be run and tested against an in-memory
stand-in for that interface.
