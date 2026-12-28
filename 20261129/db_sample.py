# %%
import logging
import sqlite3

logging.basicConfig(level=logging.INFO, format="%(message)s")
show = logging.getLogger(__name__).info   # 화면에 보여 주기 (print 와 같다고 생각하면 된다)

# %%
conn=sqlite3.connect("test.db")



# %%
conn.close()

# %%
conn.execute("DROP TABLE IF EXISTS menus")
conn.execute("""CREATE TABLE menus 
(id INTEGER PRIMARY KEY,
name TEXT NOT NULL, price INTEGER NOT NULL)""")
conn.commit()

# %%
conn.execute("INSERT INTO menus (name, price) VALUES (?, ?)"
             , ("아메리카노", 4000))
conn.commit()

# %%
rows = conn.execute("SELECT * from menus").fetchall()
show("[R] 전체: %s", rows)

# %%
conn.execute("UPDATE menus SET price = ? WHERE name = ?", (3000, "아메리카노"))
conn.commit()

# %%
rows = conn.execute("SELECT * FROM menus").fetchall()
show("[R] 전체: %s", rows)

# %%
conn.execute("DELETE FROM menus WHERE id = ?", (1,))
conn.commit()

# %%
rows = conn.execute("SELECT * FROM menus").fetchall()
show("[R] 전체: %s", rows)

# %%





