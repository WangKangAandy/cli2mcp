# SQLite CLI

This registered CLI launches `python -m sqlite3`. It takes the database filename and a SQL statement as two arguments.
Native syntax: `python -m sqlite3 <database> "<SQL>"`.
Use SELECT to inspect rows/schema, UPDATE to change selected rows, DELETE with a WHERE condition to remove selected rows, INSERT INTO to add rows, and CREATE TABLE ... AS SELECT ... for derived tables.
The SQL statement is one argument; SQL string values use SQL quoting. Do not add shell redirection.
Returned rows are printed as Python tuples. Changes are committed by the CLI.
