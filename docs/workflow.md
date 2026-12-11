# 工作剧本

回声二手音响维修柜台每天整理不同生产批次的旋钮。柜员从机拆来源、修理师兼容笔记和实际量测三路找候选，卡尺漏测时转人工。台架试装同时保存图纸、实物与量测修订，旧件售出或新版图纸覆盖序列段时重新检查。

先运行 `python3 -m app seed`。以下提交动作也可通过已认证的 `POST /commands/<命令>` 发起。

### shortlist-parts

```sh
python3 -m app call shortlist-parts --role viewer --body '{"receiver":"ax40","position":"volume","serial":110}'
```

### open-fit-trial

```sh
python3 -m app call open-fit-trial --role operator --body '{"receiver":"ax40","position":"volume","serial":110,"part":"K1","trial":"F7","note":"bench B"}'
```

### sell-part

```sh
python3 -m app call sell-part --role admin --body '{"part":"K1","expected":1,"at":103,"reason":"sold at counter"}'
```

### complete-fit-trial

```sh
python3 -m app call complete-fit-trial --role operator --body '{"trial":"F7","at":105,"fits":true,"note":"initial visual fit"}'
```

### shortlist-parts

```sh
python3 -m app call shortlist-parts --role viewer --body '{"receiver":"ax40","position":"volume","serial":110}'
```
