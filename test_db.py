from database import get_connection
connection=get_connection()
cursor=connection.cursor()
if connection.is_connected():
    print("MySql is connected successfully!")

cursor.execute("SHOW TABLES")
tables=cursor.fetchall()
print("Tables in the DB")
for table in tables:
    print(table[0])

cursor.close()
connection.close()