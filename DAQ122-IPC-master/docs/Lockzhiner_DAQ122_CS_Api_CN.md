# DAQ122 C# 接口说明文档

发布版本：V2.0.2

日期：2024-01-15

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

| **日期**     | **版本** | **作者** | **修改说明**           |
|------------|--------|--------|--------------------|
| 2023/08/27 | 1.2.2  | 郑必城    | 初始版本               |
| 2023/09/16 | 1.2.3  | 郑必城    | 更新免责声明             |
| 2023/10/16 | 1.2.6  | 郑必城    | 同步最新版本的DAQ122 CS文档 |
| 2023/10/18 | 1.2.8  | 郑必城    | 优化文档细节             |
| 2024/01/15 | 2.0.2  | 郑必城    | 更新到最新的API接口文档      |

## 1 概述

DAQ122是凌智电子推出的一款USB接口的数据采集器，可以支持最高200K采样率下同步采集8通道的模拟信号。该文档用于介绍如何使用DAQ122 C#动态库。你可以前往以下链接获取最新的DAQ122 C#例程以及动态库。

* ⭐ [获取 DAQ122 C#例程](https://gitee.com/Lockzhiner-Electronics/daq122/tree/master/example/CS_Demo)
* ⭐ [获取 DAQ122 C# 动态库](../README.md)


## 2 同步开发环境

在使用DAQ122前，我们希望您能和我们同步开发环境，目前DAQ122 C# 例程基于以下开发环境进行开发:

* Windows 10
* Visual Studio 2019 x64

> 注意
>
> 1). 进行开发前务必前往[驱动安装指南](https://gitee.com/Lockzhiner-Electronics/daq122/tree/master/drive)，按照文档正确安装驱动
>
> 2). 默认我们提供的是64位动态库，如需32位请联系淘宝客服。
>
> 3). 同步开发环境并不意味着您必须选择和我们一样的开发环境，您也可以自由选择开发环境，如果需求人数大，我们也会同步更新该环境。

## 3 DAQ122 API 接口说明

DAQ122控制类被封装在[DAQ122.cs](https://gitee.com/Lockzhiner-Electronics/daq122/blob/master/example/CS_Demo/third_party/DAQ122.cs)
，我们需要使用这个文件来对DAQ122进行配置和读写。DAQ122类提供以下API来对DAQ122下位机设备进行控制:

* CreateDevice: 创建设备
* DeleteDevice: 删除设备
* InitializeDevice: 初始化设备
* ConnectedDevice: 连接设备
* ConfigureADCSamplingParameters: 配置ADC采样参数
* ConfigADCChannel: 配置ADC采样通道
* StartADCCollection: 开始ADC采集
* StopADCCollection: 停止ADC采集
* TryReadData: 读取缓冲区内数据
* ADCDataBufferIsValid: 判断缓冲区内数据是否符合读取要求
* ClearDataBuffer: 清空设备缓冲区的数据

> 注意:
> 
> 1). 进行开发前务必前往[驱动安装指南](https://gitee.com/Lockzhiner-Electronics/daq122/tree/master/drive)，按照文档正确安装驱动

### 3.1 创建设备

```cpp
void CreateDevice();
```

> 注:
>
> 1. CreateDevice接口负责创建DAQ122设备，调用其他函数前必须先调用该函数。
> 2. 只能创建一个设备，创建新设备时需要保证没有创建其他设备，否则可能导致内存泄露

### 3.2 删除设备

```cpp
void DeleteDevice();
```

> 注:
> 
> 1. DeleteDevice接口负责删除DAQ122设备。
> 2. 如果已经创建DAQ122设备，运行结束后，需要调用该函数防止内存泄露。

### 3.3 初始化设备

```cpp
bool InitializeDevice();
```

> InitializeDevice接口负责初始化DAQ122，一般在创建设备后调用。如果初始化成功返回true，否则返回false。

> 注:
>
> 1. 请不要多次初始化设备，可能发生错误

### 3.4 连接设备

```cpp
bool ConnectedDevice();
```

> ConnectedDevice接口负责连接DAQ122，一般在初始化设备后调用。如果连接成功返回true，否则返回false。

### 3.5 开始数据采集

```cpp
bool StartADCCollection();
```

> StartADCCollection接口负责开始数据采集，如果成功返回true，否则返回false。

### 3.6 停止数据采集

```cpp
bool StopADCCollection();
```

> StopADCCollection接口负责停止数据采集，如果成功返回true，否则返回false。

### 3.7 配置ADC采样参数

```cpp
bool ConfigureADCSamplingParameters(DAQVoltage voltage, DAQSampleRate sample_rate);
```

> ConfigureADCSamplingParameters接口负责配置DAQ122，需要在连接设备后使用。如果成功返回true，否则返回false。

| Parameters(T) | Data Type     | Description |
|---------------|---------------|-------------|
| voltage       | DAQVoltage    | 输入信号的量程(mv) |
| sampling_rate | DAQSampleRate | 采样率         |

DAQVoltage共支持如下两种类型:

```cpp
enum DAQVoltage
{
    Voltage5V = 6,
    Voltage10V = 7,
};
```

DAQSampleRate共支持以下8中采样率
```cpp
enum DAQSampleRate
{
    SampleRate100 = 100,
    SampleRate500 = 500,
    SampleRate1K = 1000,
    SampleRate5K = 5000,
    SampleRate10K = 10000,
    SampleRate50K = 50000,
    SampleRate100K = 100000,
    SampleRate200K = 200000,
};
```

> 注:
>
> 1). 支持在DAQ122进行采集时动态修改采样率和量程。

### 3.8 读取DAQ122缓冲区数据

```cppw
bool TryReadData(UInt32 channel, ref double data, UInt32 read_size, UInt32 timeout = 250)
```

> TryReadData接口负责读取DAQ122缓冲区数据，如果成功返回true，超时或读取失败返回false。

| Parameters(T) | Data Type  | Description                    |
|---------------|------------|--------------------------------|
| channel       | UInt32     | 需要读取的通道                        |
| data          | ref double | 存放数据的数组，参考Demo中的使用，传入数据第一个元素即可 |
| read_size     | UInt32     | 读取数据的数目                        |
| timeout       | UInt32     | 超时时间                           |

> 注：
>
> 1. 调用该函数成功读取数据后，缓冲区将不再留有已经读取的数据
> 
> 2. 请检查data开辟的空间是否已经足够

### 3.9 配置ADC采样通道

```cpp
public bool ConfigADCChannel(UInt32 channel)
```

| Parameters(T) | Data Type  | Description           |
|---------------|------------|-----------------------|
| channel       | UInt32     | 需要使能的ADC通道，由8位二进制数据组成 |

DAQADCChannel 支持以下类型，可以通过或运算来方便的选择channel
```cpp
enum DAQADCChannel
{
    None = 0b00000000,       /// 全不选 | 软件触发
    AIN1 = 0b00000001,       /// ADC通道1
    AIN2 = 0b00000001 << 1,  /// ADC通道2
    AIN3 = 0b00000001 << 2,  /// ADC通道3
    AIN4 = 0b00000001 << 3,  /// ADC通道4
    AIN5 = 0b00000001 << 4,  /// ADC通道5
    AIN6 = 0b00000001 << 5,  /// ADC通道6
    AIN7 = 0b00000001 << 6,  /// ADC通道7
    AIN8 = 0b00000001 << 7,  /// ADC通道8
    AIN_ALL = 0b11111111  ,  /// ADC通道8
};

```

> 注:
> 1. channel由8位二进制组成，从右到左每一位分别代表通道1到通道8。例如0b00001111代表开启通道1-4
> 2. 可以通道对DAQADCChannel做或运算来方便的选择channel。例如选择通道1-2可以表示为 (UInt32)(DAQADCChannel.AIN1 | DAQADCChannel.AIN2);
> 3. 如果未配置则默认开始8通道来读取数据

### 3.10 判断缓冲区内数据是否符合读取要求

```cpp
public bool ADCDataBufferIsValid(UInt32 data_num) 
```


| Parameters(T) | Data Type | Description             |
|---------------|-----------|-------------------------|
| data_num      | UInt32    | 缓冲区内数据需要data_num才返回true |

### 3.11 清空设备缓冲区的数据

```csharp
public void ClearDataBuffer();
```

> ClearDataBuffer 接口负责清空设备缓冲区的数据。

> 注:
> 1. 该函数会自适应ConfigADCChannel配置的ADC通道

## 4 动态库基本使用思路

1. 创建并连接设备：CreateDevice -> InitializeDevice -> ConnectedDevice 
2. 配置采样率并开始采集数据: ConfigureSamplingParameters -> StartCollection -> ConfigureSamplingParameters(如果需要)
3. 停止采集: StopCollection
4. 确认不再开始采集，此时删除设备: DeleteDevice

## 5 Bug反馈或希望新增接口

如果您碰到Bug(希望新增接口)，请前往[DAQ122 Issues](https://gitee.com/Lockzhiner-Electronics/daq122/issues)反馈Bug(描述您需要的接口信息)，我们将尽快与您沟通并及时解决Bug.