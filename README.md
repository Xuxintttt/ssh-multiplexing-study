# SSH 复用中的跨流干扰与连接数选择

**作者　[Xuxintttt](https://github.com/Xuxintttt)**

我是一名有数学基础、热爱计算机的学生。使用 Claude Code 时，我注意到一个现象。大文件正在下载，另一条很小的请求偶尔也会超时。我想知道它究竟在等什么，以及多开一条 SSH 连接能省下多少等待。

[阅读黑白 PDF](paper.pdf) · [阅读论文全文](paper.md) · [数据与定义](data/README.md) · [复算结果](results/summary.json)

这是基于 [DuskRain NetworkFix](https://github.com/Xuxintttt/duskrain-networkfix/tree/e34a4768d1331a35f7c89c069e3d891ee17c3dcf) 的数学建模与网络测量预印本，未经同行评审。研究对象是 Windows 上 Claude Cage 0.2.5 使用的 Mihomo SSH 出站。项目后来也在 [Claude Cage Workbench](https://github.com/Xuxintttt/Claude-Cage-Workbench) 中保留了这项定制逻辑。

## 主要结果

1. 两条流独立均匀地分给 m 条常驻 SSH 连接时，同连接概率为 1/m。给定传输时序且最多只有一个有效阻塞源时，平均跨流等待才直接满足反比关系。论文给出了多个阻塞源重叠时的精确公式和误差上界。
2. 在反比干扰和线性资源成本模型下，增加第 m+1 条连接的条件是 A > Bm(m+1)。多源重叠可能破坏这一决策规则。论文第 4 节给出了反例。
3. 三轮共有 64 对同步 HTTPS 请求。大下载经共享路径时，严格负载窗口内共享侧有 2/12 次超时，独立侧有 0/12 次。改变窗口定义后分别为 2/14 和 1/14。三轮全程的两侧成功数分别为 61/64 和 63/64。
4. 若要求下载和交互绝不共用同一外层连接，且可以准确分类，两条连接足以实现最小隔离。现有实验未比较不同规模的常驻池，不能确定一般负载下的最优连接数。

## 复算

使用 Python 3.10 或更高版本，在仓库根目录运行以下命令。只依赖标准库，不发起网络请求。

```sh
python scripts/analyze.py
```

程序校验两份 CSV 的摘要，按成对起止时刻重建负载阶段，枚举小规模随机分配检验期望公式，检查误差界与整数最优解，并将重算结果与已提交的 JSON 比较。运行 `python scripts/analyze.py --write` 可以重建结果文件。

[原实验的三轮对照摘要](https://github.com/Xuxintttt/duskrain-networkfix/blob/e34a4768d1331a35f7c89c069e3d891ee17c3dcf/docs/validation.md)与本文的观测范围一致。只公布 64 对请求的相对时刻、耗时、返回码及三轮下载窗口。未附节点配置、认证信息、会话内容或完整实机日志。

## 重建论文

排版采用黑白正文、数学公式和三线表。先安装 [排版依赖](requirements.txt)，准备 Noto Serif SC 可变 TrueType 字体，将环境变量 `CJK_FONT` 设为字体路径。Windows 默认查找 `C:/Windows/Fonts/NotoSerifSC-VF.ttf`。在仓库根目录运行以下命令。

```sh
python -m pip install -r requirements.txt
python scripts/typeset.py
```

论文正文在 `paper.md`，用 HTML 分页注释标示版面边界。字体版本、排版库及操作系统可能影响换行。发布版排版环境为 Python 3.12。

## 研究说明

本研究从一个个人项目的实际问题出发。文中给出的 1、2、3、4、9 条连接来自假设成本下的条件计算，不代表某台机器的测速排名。本文使用 AI 辅助整理资料、数学推导、代码复核及排版。
