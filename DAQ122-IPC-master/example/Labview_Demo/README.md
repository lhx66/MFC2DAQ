# DAQ122 Labview Timer 代码例程使用文档

发布版本：V2.0.1

日期：2024-01-12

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

| **日期**     | **版本** | **作者** | **修改说明**          |
|------------|--------|--------|-------------------|
| 2024/01/12 | 2.0.1  | 郑必城    | 更新Labview While文档 |

## 2 项目介绍

该项目使用While循环不断读取数据

> 注意
>
> 1). 进行开发前务必前往[驱动安装指南](https://gitee.com/Lockzhiner-Electronics/daq122/tree/master/drive)，按照文档正确安装驱动
>
> 2). 默认我们使用的是32位动态库，如需64位请前往[DAQ122 Labview 动态库](https://gitee.com/Lockzhiner-Electronics/DAQ122-IPC/tree/master/lib/Windows/libdaq/lib)替换为64位动态库使用。
>
> 3). 请前往[DAQ122 API使用文档](../../docs/README.md)获取最新的API文档以及动态库资讯。
>
> 4). 同步开发环境并不意味着您必须选择和我们一样的开发环境，您也可以自由选择开发环境，如果需求人数大，我们也会同步更新该环境。
> 
> 5). 禁止使用 Labview 自带的停止运行来关闭程序，否则动态库会出现问题，此时需要彻底重启 Labview 软件。
> 
> 6). 务必使用 Labview 项目中自带的 Stop 按钮来停止采集。如果程序异常退出，请直接彻底关闭 Labview 并重启程序。

## 2 例程使用教程

打开`DAQ122.lvproj`

![img_2.png](images/img_2.png)

打开`Main.vi`

![img.png](images/img_4.png)

运行`Main.vi`
![img_1.png](images/img.png)

## 3 前面板界面展示

![img.png](images/img_1.png)

## 4 后面板界面展示

![img_3.png](images/img_3.png)

## 5 只开启部分通道

![Alt text](images/img_5.png)

## 6 核心文件或文档

* ✴️ [DAQ122 驱动安装文档](../../../drive)
* ✴️ [DAQ122 动态库存放目录](../../../lib)

## 7 Bug反馈

请前往[DAQ122 Issues](https://gitee.com/Lockzhiner-Electronics/daq122/issues)反馈Bug，我们将尽快与您沟通并及时解决Bug.