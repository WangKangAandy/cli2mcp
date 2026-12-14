"""Trusted reference calls for capability tests only; never supplied to an Agent."""
CALLS={
    'git-branch':[('git_switch',{'repository':'repo','branch':'analysis','create':True})],
    'git-tag':[('git_tag',{'repository':'repo','tag':'release-1','message':'First release'})],
    'git-add':[('git_add',{'repository':'repo','paths':['notes.txt']}),('git_commit',{'repository':'repo','message':'Add notes'})],
    'git-remove':[('git_remove',{'repository':'repo','paths':['obsolete.txt']}),('git_commit',{'repository':'repo','message':'Remove obsolete'})],
    'sqlite-update':[('sqlite_sql',{'database':'inventory.db','sql':"UPDATE inventory SET stock=stock+5 WHERE item='pen';"})],
    'sqlite-delete':[('sqlite_sql',{'database':'inventory.db','sql':'DELETE FROM inventory WHERE stock=0;'})],
    'sqlite-insert':[('sqlite_sql',{'database':'inventory.db','sql':"INSERT INTO inventory VALUES ('ruler',9,3);"})],
    'sqlite-summary':[('sqlite_sql',{'database':'inventory.db','sql':'CREATE TABLE summary AS SELECT SUM(stock*price) AS total_value FROM inventory;'})],
    'rg-error':[('rg_search',{'pattern':'ERROR','path':'text/app.log','literal':True})],
    'rg-literal':[('rg_search',{'pattern':'a+b','path':'text/literal.txt','literal':True})],
    'rg-word':[('rg_search',{'pattern':'cat','path':'text/words.txt','whole_word':True})],
    'rg-case':[('rg_search',{'pattern':'ready','path':'text/status.txt','ignore_case':True})],
}
