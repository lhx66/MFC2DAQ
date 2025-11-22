# DAQ122 驱动安装文档

发布版本：V1.2.8

日期：2023-10-18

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

| **日期**     | **版本** | **作者** | **修改说明**  |
|------------|--------|--------|-----------|
| 2023/08/27 | 1.2.2  | 郑必城    | 初始版本      |
| 2023/10/18 | 1.2.8  | 郑必城    | 优化文档，补充细节 |

## 1 简介

DAQ122基于libusb开发，运行其他部分前，请参考该文档正确安装驱动。

## 2 Windows 下驱动安装

本教程使用`zadig-2.8`来安装libusb驱动，具体流程如下:

> 注: 如果不想使用本目录下提供的`zadig`,您可以前往[zadig官网](https://zadig.akeo.ie/)来获取最新的软件。

### 2.1 调整设置

打开`zadig`，点击`Options`

![img_1.png](images/img_1.png)

继续点击`List All Devices`

![img_2.png](images/img_2.png)

选择DAQ122设备

![img_3.png](images/img_3.png)

切换要安装的驱动到`WinUSB`

![img_4.png](images/img_4.png)

### 2.2 安装驱动

点击`Install Driver`或 `Reinstall Driver`

![img_5.png](images/img_5.png)

## 3 Linux下安装

以Debian/Ubuntu为例子，你需要安装以下依赖库

```bash
# 如果需要进行二次开发
sudo apt install -y cmake build-essential

# 如果需要运行上位机
sudo apt-get install -y qt5-default qtcreator libyaml-cpp-dev 
```

## 4 Bug反馈

请前往[DAQ122 Issues](https://gitee.com/Lockzhiner-Electronics/daq122/issues)反馈Bug，我们将尽快与您沟通并及时解决Bug.