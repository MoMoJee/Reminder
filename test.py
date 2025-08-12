import datetime

print(datetime.datetime.now(datetime.timezone.utc))  # 输出当前UTC时间
print(datetime.datetime.now(datetime.timezone.utc))  # 输出当前UTC时间
print(datetime.datetime.now())  # 输出当前本地时间
print(datetime.datetime.now(datetime.timezone.utc).astimezone())  # 输出当前本地时间
print(datetime.datetime.now(datetime.timezone.utc).astimezone(datetime.timezone.utc))