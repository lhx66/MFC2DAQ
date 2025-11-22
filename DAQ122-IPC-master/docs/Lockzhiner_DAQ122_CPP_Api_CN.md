# DAQ122 C++ 接口说明文档

发布版本：V2.0.5

日期：2024-12-19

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
| 2023/08/27 | 1.2.2  | 郑必城    | 初始版本                |
| 2023/09/16 | 1.2.3  | 郑必城    | 更新免责声明              |
| 2023/10/18 | 1.2.8  | 郑必城    | 同步最新版本的DAQ122 C++文档 |
| 2024/01/11 | 2.0.0  | 郑必城    | 同步最新版本的DAQ122 C++文档 |
| 2024/03/11 | 2.0.4  | 郑必城    | 修复C++ API错误的Bug |
| 2024/03/13 | 2.0.4  | 郑必城    | 修复电压量程错误的Bug |
| 2024/12/19 | 2.0.5  | 黄展坤   | 补充TryReadADCData接口的三种重载形式说明 |

## 1 概述

DAQ122是凌智电子推出的一款USB接口的数据采集器，可以支持最高200K采样率下同步采集8通道的模拟信号。该文档用于介绍如何使用DAQ122 C++动态库，你可以前往:

* ⭐ [获取 DAQ122 C++ 例程](https://gitee.com/Lockzhiner-Electronics/daq122/tree/master/example/CPP_QT_Demo)
* ⭐ [获取 DAQ122 C++ 动态库](../README.md)

## 2 同步开发环境

在使用DAQ122前，我们希望您能和我们同步开发环境，目前DAQ122 C++ 例程基于以下开发环境进行开发:

* Windows 10
* QtCreator 11.0.2
* QT5.15.2
* MSVC2019 x64

> 注意
>
> 1). 进行开发前务必前往[驱动安装指南](https://gitee.com/Lockzhiner-Electronics/daq122/tree/master/drive)，按照文档正确安装驱动
>
> 2). 如果您之前没有安装过Qt或者安装速度比较慢，您可以前往 [通过换源实现在线快速安装QT](https://www.yuque.com/a192161647/qt/ift2lymrz2hmgzee?singleDoc#%20%E3%80%8A%E9%80%9A%E8%BF%87%E6%8D%A2%E6%BA%90%E5%AE%9E%E7%8E%B0%E5%9C%A8%E7%BA%BF%E5%BF%AB%E9%80%9F%E5%AE%89%E8%A3%85QT%E3%80%8B)来安装Qt。
>
> 3). 同步开发环境并不意味着您必须选择和我们一样的开发环境，您也可以自由选择开发环境，如果需求人数大，我们也会同步更新该环境。

## 3 DAQ122 API 接口说明

DAQ122类提供以下API来对DAQ122下位机设备进行控制:

* InitializeDevice: 初始化设备
* ConnectedDevice: 连接设备
* ConfigureADCParameters: 配置设备
* StartADCCollection: 开始采集
* StopADCCollection: 停止采集
* TryReadADCData: 读取缓冲区内数据（提供三种重载形式）
* GetLegalSampleRate: 获取DAQ122支持的采样率列表
* GetLegalVoltage: 获取DAQ122支持的电压量程列表
* GetLegalChannelSize: 获取DAQ122支持的通道数
* GetBufferDataSize: 获取某通道缓冲区中的元素数目
* ClearDataBuffer: 清空设备缓冲区的数据

> 注意:
>
> 1). 进行开发前务必前往[驱动安装指南](https://gitee.com/Lockzhiner-Electronics/daq122/tree/master/drive)，按照文档正确安装驱动

### 3.1 初始化设备

```cpp
bool InitializeDevice();
```

> InitializeDevice接口负责初始化DAQ122，一般在创建设备后调用。如果初始化成功返回true，否则返回false。

> 注:
>
> 1). 请不要多次初始化设备，可能发生错误

### 3.2 连接设备

```cpp
bool ConnectedDevice();
```

> ConnectedDevice接口负责连接DAQ122，一般在初始化设备后调用。如果连接成功返回true，否则返回false。

### 3.3 开始数据采集

```cpp
bool StartADCCollection();
```

> StartADCCollection接口负责开始数据采集，如果成功返回true，否则返回false。

### 3.4 停止数据采集

```cpp
bool StopADCCollection();
```

> StopADCCollection接口负责停止数据采集，如果成功返回true，否则返回false。

### 3.5 配置DAQ122

```cpp
bool ConfigureADCParameters(DAQADCSampleRate sample_rate, DAQADCVoltage voltage);
```

> ConfigureADCParameters接口负责配置DAQ122，需要在连接设备后使用。如果成功返回true，否则返回false。

| Parameters(T) | Data Type        | Description |
|---------------|------------------|-------------|
| sampling_rate | DAQADCSampleRate | 采样率         |
| voltage       | DAQADCVoltage    | 输入信号的量程(mv) |

DAQSampleRate共支持以下8中采样率

```cpp
enum class DAQADCSampleRate {
  SampleRate10 =   10,         ///< 10采样率
  SampleRate100 = 100,         ///< 100采样率
  SampleRate500 = 500,         ///< 500采样率
  SampleRate1K = 1000,         ///< 1K采样率
  SampleRate5K = 5000,         ///< 5K采样率
  SampleRate10K = 10000,       ///< 10K采样率
  SampleRate50K = 50000,       ///< 50K采样率
  SampleRate100K = 100000,     ///< 100K采样率
  SampleRate200K = 200000,     ///< 200K采样率
};
```


DAQVoltage共支持如下两种类型:

```cpp
enum class DAQADCVoltage {
  Voltage5V = 6,      ///< 5V电压量程
  Voltage10V = 7,     ///< 10V电压量程
};
```

> 注:
>
> 1). 支持在DAQ122进行采集时动态修改采样率和量程。

### 3.6 读取DAQ122缓冲区数据

TryReadADCData接口提供了三种重载形式来读取DAQ122缓冲区数据，所有重载版本在成功时返回true，失败时返回false。

#### 3.6.1 带超时时间的读取接口

```cpp
bool TryReadADCData(uint8_t channel, double* read_buffer, uint32_t read_size, uint32_t timeout);
```

> 该接口负责在指定超时时间内读取DAQ122缓冲区数据。

| Parameters(T) | Data Type | Description               |
|---------------|-----------|---------------------------|
| channel       | uint8_t   | 需要读取的通道                   |
| read_buffer   | double*   | 存放数据的数组，需要传入一个可以写的double数组头元素指针 |
| read_size     | uint32_t  | 读取数据的数目                   |
| timeout       | uint32_t  | 超时时间                      |

> 注：
>
> 1). 超时时间仅用于判断在指定的时间内缓冲区内数据是否达到读取要求，读取数据的时间不会被计算在内
>
> 2). 该读取数据函数对于每一个通道是线程安全的，但同一时间只能有一个线程读取某一通道

#### 3.6.2 不带超时时间的读取接口

```cpp
bool TryReadADCData(uint8_t channel, double* read_buffer, uint32_t read_size);
```

> 该接口负责读取DAQ122缓冲区数据，不设置超时时间。

| Parameters(T) | Data Type | Description               |
|---------------|-----------|---------------------------|
| channel       | uint8_t   | 需要读取的通道                   |
| read_buffer   | double*   | 存放数据的数组，需要传入一个可以写的double数组头元素指针 |
| read_size     | uint32_t  | 读取数据的数目                   |

> 注：
>
> 1). 该读取数据函数对于每一个通道是线程安全的，但同一时间只能有一个线程读取某一通道

#### 3.6.3 单个数据读取接口

```cpp
bool TryReadADCData(uint8_t channel, double* read_buffer);
```

> 该接口负责从缓冲区读取单个数据。

| Parameters(T) | Data Type | Description               |
|---------------|-----------|---------------------------|
| channel       | uint8_t   | 需要读取的通道                   |
| read_buffer   | double*   | 存放数据的指针，需要传入一个可以写的double指针 |

> 注：
>
> 1). 该读取数据函数对于每一个通道是线程安全的，但同一时间只能有一个线程读取某一通道

#### 通用注意事项

> 1). 调用任何TryReadADCData函数成功读取数据后，缓冲区将不再留有已经读取的数据
>
> 2). 请检查read_buffer开辟的空间是否已经足够

### 3.7 获取DAQ122支持的采样率列表

```cpp
const std::vector<DAQSampleRate>& GetLegalSampleRate();
```

> GetLegalSampleRate 负责获取DAQ122支持的采样率列表


### 3.8 获取DAQ122支持的电压量程列表

```cpp
const std::vector<DAQVoltage>& GetLegalVoltage();
```

> GetLegalVoltage 负责获取DAQ122支持的电压量程列表

### 3.9 获取DAQ122支持的通道数

```cpp
const uint8_t GetLegalChannelSize();
```

> GetLegalChannelSize 负责获取DAQ122支持的通道数

### 3.10 获取某通道缓冲区中的元素数目

```cpp
uint32_t GetBufferDataSize(int channel);
```

> GetBufferDataSize 获取某通道缓冲区中的元素数目

| Parameters(T) | Data Type | Description |
|---------------|-----------|-------------|
| channel       | int       | 需要读取的通道     |

### 3.11 清空设备缓冲区的数据

```cpp
void ClearDataBuffer();
```

> ClearDataBuffer 接口负责清空设备缓冲区的数据。

> 注意:
> 
> 1). 请不要频繁调用该接口！DAQ122底层缓冲区为无锁缓冲区，调用该接口时可能会阻止缓冲区调用时的出入队。
> 
> 2). 该接口只能获取缓冲区中元素个数的预测值，而不是准确值，实际个数会有少许偏差(误差在10以内)。

## 4 Bug反馈或希望新增接口

如果您碰到Bug(希望新增接口)，请前往[DAQ122 Issues](https://gitee.com/Lockzhiner-Electronics/daq122/issues)反馈Bug(描述您需要的接口信息)，我们将尽快与您沟通并及时解决Bug.