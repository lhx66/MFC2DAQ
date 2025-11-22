# DAQ122 QT CMake 二次开发例程

发布版本：V2.0.4

日期：2024-01-21

文件密级：□绝密 □秘密 □内部资料 ■公开

---

**免责声明**

本文档按“现状”提供，福州凌睿智捷电子有限公司（“本公司”，下同）不对本文档的任何陈述、信息和内容的准确性、可靠性、完整性、适销性、特定目的性和非侵权性提供任何明示或暗示的声明或保证。本文档仅作为使用指导的参考。

由于产品版本升级或其他原因，本文档将可能在未经任何通知的情况下，不定期进行更新或修改。

**读者对象**

本文档主要适用于以下工程师：

- 技术支持工程师
- 软件开发工程师

**修订记录**

| **日期**     | **版本** | **作者** | **修改说明**            |
|------------|--------|--------|---------------------|
| 2023/10/20 | 1.2.9  | 郑必城    | 初始化文档               |
| 2024/01/24 | 2.0.4  | 郑必城    | 更新Linux Aarch64导航文档 |

# 1 Windows下编译

## 1.1 打开项目

打开QtCreator

![img.png](images/img.png)

点击打开项目

![img_1.png](images/img_1.png)

选择CMakeLists.txt并打开

![img_2.png](images/img_2.png)

## 1.2 编译并运行二次开发例程

切换编译状态位Release后点击运行按钮运行程序

![img_3.png](images/img_3.png)

# 2 Linux下编译

进入例程目录

```bash
cd /path/to/DAQ122-IPC/example/CPP_QT_Demo/DAQ_CMake_Demo
```

执行编译

```bash
mkdir build
cd build
cmake ..
make -j8
```

打开软件

```bash
sudo ./QTDemo
```

# 3 开始采集数据

点击下图的两个按钮即可开始采集数据

![img_4.png](images/img_4.png)

# 4 Bug反馈

请前往[DAQ122 Issues](https://gitee.com/Lockzhiner-Electronics/daq122/issues)反馈Bug，我们将尽快与您沟通并及时解决Bug.