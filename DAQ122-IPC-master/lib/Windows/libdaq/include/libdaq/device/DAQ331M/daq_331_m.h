#if USE_DAQ331M
#pragma once

#include "libdaq/device/base_device.h"
#include <iomanip>

namespace libdaq {
namespace device {
/**
 * @brief DAQ331M设备控制类
 *
 * - 数据包特性：命令回传包固定32个字节，数据回传包固定500个字节。
 * -
 * 由于数据包特性，DAQ331M将不再统一处理数据接收环节，改为每一次发送命令后单独处理接收命令回传包。
 * -
 * 当发送开始采集命令后，打开数据接收线程接收数据，此时不再允许发送除停止采集命令外的所有命令。
 */
class DAQ331M : public BaseDevice {
 public:
  DAQ331M();
  ~DAQ331M() override;

  const std::string& GetHardwareVersion() override;
  const std::string& GetBootLoaderVersion() override;
  const std::string& GetSoftwareVersion() override;
  const std::string& GetSNVersion() override;
  const std::string& GetMCUUIDVersion() override;
  const std::string& GetDeviceAddress() override;
  const std::string& GetMacAddress() override;
  const std::string& GetIPAddress() override;
  const std::string& GetNetMask() override;
  const std::string& GetGateway() override;
  const std::string& GetServerPort() override;
  const std::string& GetRTC() override;

  bool UseSerialBackend(const std::string& uart_name, uint32_t baud_rate) override;
  bool UseTCPClientBackend(const std::string &ip_address, int port) override;
  bool UseModbusRTUBackend(const std::string &uart_name, int baud_rate, int address) override;

  bool InitializeDevice() override;
  bool ConnectedDevice() override;

  bool ConfigureADCParameters(DAQADCSampleRate sample_rate, DAQVoltage voltage) override;
  bool ConfigADCSampleRate(DAQADCSampleRate sample_rate) override;
  bool ConfigADCVoltage(const DAQVoltage& voltage) override;
  bool StartADCCollection() override;
  bool StopADCCollection() override;
  bool ConfigADCChannel(uint8_t channel) override;
  bool ADCEnableChannelIsLegal(uint8_t channel_state) override ;

  bool ConfigDACMode(const DAQDACChannel &channel, const DAQDACMode &mode) override;
  bool ConfigDACDirectCurrentData(const DAQDACChannel &channel, double data) override;
  bool ConfigDACWaveData(const DAQDACChannel &channel, uint32_t frequency, const std::vector<double> &data) override;
  bool StartDAC(const DAQDACChannel& channel) override;
  bool StopDAC(const DAQDACChannel& channel) override;

  bool ConfigGPO(int gpo_channel) override;
  std::vector<uint8_t> ReadGPI() override;
  bool ConfigGPI(uint8_t gpi_mode) override;
  bool ClearGPICount(uint32_t gpi_channel) override;

  bool ConfigPWM(DAQPWMChannel channel, uint32_t frequency, uint16_t duty_cycle) override;
  bool StartPWM(DAQPWMChannel channel) override;
  bool StopPWM(DAQPWMChannel channel) override;

  bool ConfigCounter(DAQCounterChannel channel, DAQCounterMode mode, DAQCounterTriggerType type) override;
  bool StartCounter(DAQCounterChannel channel) override;
  bool StopCounter(DAQCounterChannel channel) override;
  bool ClearCounter(DAQCounterChannel channel) override;
  std::vector<uint32_t> ReadCounter() override;

  bool EraseFirmware() override;
  bool UpgradeFirmware(const std::vector<uint8_t> &send_data) override;
  bool RunToMainProgram() override;
  bool InquireMCUMode() override;
  bool SetSN(const std::vector<uint8_t> &data) override;
  bool SetVersionInformation(const std::vector<uint8_t> &data) override;
  bool SetVerification(const std::vector<uint8_t> &data) override;
  bool SwitchingCommunicationProtocols() override;
  bool SetDeviceAddress(uint8_t addr) override;
  bool SetMacAddress(const std::vector<uint8_t> &data) override;
  bool SetNetConfig(const std::vector<uint8_t> &data) override;
  bool SetServerPort(const std::vector<uint8_t> &data) override;

  bool ResetSystem() override;
  bool RestoreFactoryConfiguration() override;
  bool SetRTC(const std::vector<uint8_t> &data) override;
  bool SwitchTF(bool state) override;

 protected:
  bool ReceiveData(int timeout) override;
  bool ModbusReceiveData() override;
  bool ParseData(const unique_ptr<uint8_t>& raw_data_buffer,
                 int raw_data_size) override;
  void ReceiveThreadFunction() override;

  bool SendCommand(uint16_t command, const std::vector<uint8_t>& data) override;
  bool SendStopCollection() override;

  bool GetSoftwareVersionFunction(uint8_t*) override;
  bool GetHardwareVersionFunction(uint8_t*) override;
  bool GetBootLoaderFunction(uint8_t*) override;
  bool GetADCFunction(uint8_t*) override;
  bool ModbusGetADCFunction(uint8_t*) override;
  bool GetGPIFunction(uint8_t*) override;
  bool GetCounterFunction(uint8_t*) override;
  bool GetSNFunction(uint8_t *) override;
  bool GetMCUUIDFunction(uint8_t *) override;
  bool GetDeviceAddressFunction(uint8_t *) override;
  bool GetMacAddressFunction(uint8_t *) override;
  bool GetIPConfigFunction(uint8_t *) override;
  bool GetServerPortFunction(uint8_t *) override;
  bool GetRTCFunction(uint8_t *) override;

 private:
  std::vector<uint8_t> temp_data_;
};
}  // namespace device
}  // namespace libdaq
#endif