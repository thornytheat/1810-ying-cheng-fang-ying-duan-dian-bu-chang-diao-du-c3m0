# 影城放映断点补场调度

停映样本含未恢复截尾记录；备用厅容量只给还能赶上下个场次的单据。 工作台面向影城值班经理，处理放映故障处理单和预留备用补场窗口。

```sh
docker compose up --build -d
docker compose exec -T app pytest -q
```

工作台 `http://localhost:18209`。按分区筛选，点选记录可展开四项实测、修订链和模型的局部响应。重算容量后导出对账 CSV，签发回执留存在本地数据卷。接口说明位于 `/docs`。

```sh
docker compose exec -T app python -m screeninterval.cli evidence
docker compose exec -T app python -m screeninterval.cli compare --capacity 0
docker compose down
```

[使用手册](docs/OPERATIONS.md) · [字段和算法](docs/SPEC.md) · [模块和陷阱](docs/DEPTH.md)
