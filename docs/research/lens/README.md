# 镜头研究笔记

本目录存放镜头相关的研究笔记，包括第三方镜头限制、光学校正和颜色适配。机主在 2026-12-18 决定：研究笔记全部放进仓库。

这些笔记只记录离线证据和推断，**不能**当作安装成功、开机成功或实拍通过的证明。

## 文档

| 日期 | 文件 | 内容 |
|---|---|---|
| 12-02 | `2026-12-02-third-party-lens-restrictions.md` | 第三方镜头的 AF、光圈、防抖等功能限制总报告 |
| 12-02 | `2026-12-02-lens-restriction-db.md` / `.json` | 限制项数据库 |
| 12-07 | `2026-12-07-photo-lens-optimization.md` | 静态照片限制、`.lcp` 导入可行性；部分结论已被 12-18 修正 |
| 12-07 | `2026-12-07-optical-correction-format.md` | `lensfile.bin`、`OldAmtCL.bin` 格式和 6B/8B/9B 编解码 |
| 12-07 | `2026-12-07-still-photo-restriction-matrix.json` | 静态照片限制矩阵 |
| 12-18 | `2026-12-18-lens-correction.md` | 原厂镜头校正的数据来源、处理链、改写可行性 |
| 12-18 | `2026-12-18-body-data-and-option2.md` | 机内数据盘点、往机身加数据、色卡标定、方案二深度检查 |
| 12-18 | `2026-12-18-alternatives-and-body-side-compute.md` | 备选方案总表；机身替 Sigma 计算原厂 E 卡口式光学曲线的可行性与算法 |

12-02 和 12-07 的笔记是从本地研究目录原样复制进来的，只把本机绝对路径换成了 `<workspace>/`。笔记里提到的 `converter/`、`tests/` 等代码没有一起复制，仍在本地研究目录。

## 复现脚本（`dev/lens/`）

这些脚本只读取机主自己的 retail 2.01 文件，不打开 USB，也不随包附带任何固件字节：

- `inspect_lens_correction.py`：检查 8 个固定指令窗口，解析 `OldAmtCL.bin` 和 `lensfile.bin`，可选运行焦距码/距离码换算。
- `decode_oldamtcl.py`：用 Sony 自己的曲线解码器在 Unicorn 中解码 OldAmtCL 网格点。
- `emulate_ec_hook.py`：运行 `job_EC_SetLensCorrectParam`，分别在原版和模拟挂钩下执行，并比较结果。

需要 `unicorn`；`inspect_lens_correction.py` 在不加 `--emulate` 时只用标准库。
