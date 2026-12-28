# 数据字典

数据源为 2026 年 12 月 8 日 DuskRain NetworkFix 的三轮同步对照实验。试验顺序 P1、I1、P2 固定，探测两侧保持不变。P1 与 P2 让共享侧承载下载，I1 让独立侧承载下载。每轮只设置一条受控的大下载流。下载服务为 Cloudflare Speed Test，两个小型探测同时访问同一 gstatic HTTPS 端点。

原始实验通过 [成对探测脚本](https://github.com/Xuxintttt/duskrain-networkfix/blob/e34a4768d1331a35f7c89c069e3d891ee17c3dcf/diagnostics/shared_transport_probe.py) 和 [curl 计时封装](https://github.com/Xuxintttt/duskrain-networkfix/blob/e34a4768d1331a35f7c89c069e3d891ee17c3dcf/diagnostics/proxy_regression_harness.py) 完成。项目发布时的[验证摘要](https://github.com/Xuxintttt/duskrain-networkfix/blob/e34a4768d1331a35f7c89c069e3d891ee17c3dcf/docs/validation.md)提供全轮成功计数。这里没有混入其后单独部署的 57/58 验收样本。

## pairs.csv

保留三轮全部 64 对、128 次请求。每行一对。列前缀 s 表示共享侧，i 表示每条转发独立建连的实验侧。

| 字段 | 定义 |
| --- | --- |
| round | 实验轮次 |
| pair | 轮内从 0 开始的配对编号，沿用原记录 |
| s_start_us、i_start_us | 相对本轮起点的外层计时起始值，微秒 |
| s_end_us、i_end_us | 外层计时终点，微秒，包含进程启动和调度等开销 |
| s_total_us、i_total_us | curl 报告的 time_total，微秒，含成功和超时的实际停止耗时 |
| s_rc、i_rc | 0 为成功且收到 HTTP 204，28 为超时。没有其他返回码 |

## windows.csv

每行一轮。load_path 标记承载受控下载的路径。body_start_us 与 body_end_us 为首块与末块响应体的本地观测时刻，使用与配对相同的相对时钟。body_bytes 是收到的响应体字节数。下载的限速为 2,000,000 B/s。每轮下载前后各安排 25 秒窗口。连接阶段时限为 4 秒，单次小探测总时限为 6 秒。并发预算包括下载、两路探测以及独立的节点 TCP 探测，不能从该预算推算 SSH 连接数。

## 重建方法

1. 按轮次和编号配对，将原始相对秒值四舍五入到最接近的整数微秒。只保留上述时间、返回码与下载字节数。原始文件中的绝对时间、设备、节点、地址和日志未发布。
2. 验证配对完整、两请求重叠且启动偏差不超过 250,000 微秒。三轮均符合。重新计算阶段后与原程序的成对分类逐项核对。
3. 设请求对的起点取两路较早值，终点取较晚值。终点不迟于负载起点归为 before，起点不早于负载终点归为 after，完整落入窗口归为 during，剩余归入 transition。替代分类仅看请求对的起点是否位于左闭右开的下载窗口。
4. 只使用 curl 的实际耗时计算成本。保留超时事件，未把失败填成某个假想成功时间。各行等权。采样在同轮内可能相关。

分析程序只读取本目录的两个 CSV。重新计算不需要 GitHub 认证、网络请求、个人账户或服务器。数据足以复核论文中的样本统计，不支持还原逐包重传或推断实际连接池大小。
