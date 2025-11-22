#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CRC16-Modbus校验工具
用于Modbus RTU协议的数据校验

作者: Claude Code
日期: 2025-11-15
"""

import sys
import argparse
from typing import Union, List


class CRC16Modbus:
    """CRC16-Modbus校验计算器"""

    def __init__(self):
        # Modbus多项式: 0x8005 (初始值: 0xFFFF, 反向: True, 输出反向: True)
        self.initial_value = 0xFFFF
        self.polynomial = 0xA001  # 0x8005的反向表示

    def calculate(self, data: Union[bytes, bytearray, List[int]]) -> bytes:
        """
        计算CRC16校验码

        Args:
            data: 输入数据 (bytes, bytearray, 或 int列表)

        Returns:
            bytes: 2字节的CRC校验码 (低字节在前, 高字节在后)
        """
        if isinstance(data, list):
            data = bytes(data)
        elif not isinstance(data, (bytes, bytearray)):
            raise ValueError("数据类型必须是 bytes, bytearray 或 int列表")

        crc = self.initial_value

        for byte in data:
            crc ^= byte

            for _ in range(8):
                if crc & 0x0001:
                    crc = (crc >> 1) ^ self.polynomial
                else:
                    crc >>= 1

        # 返回低字节在前, 高字节在后
        return bytes([crc & 0xFF, (crc >> 8) & 0xFF])

    def verify(self, data: bytes) -> bool:
        """
        验证CRC校验码是否正确

        Args:
            data: 完整数据包 (包含2字节CRC)

        Returns:
            bool: 校验是否通过
        """
        if len(data) < 2:
            return False

        message = data[:-2]
        received_crc = data[-2:]
        calculated_crc = self.calculate(message)

        return calculated_crc == received_crc

    def add_crc(self, data: Union[bytes, bytearray, List[int]]) -> bytes:
        """
        为数据添加CRC校验码

        Args:
            data: 原始数据

        Returns:
            bytes: 添加CRC后的完整数据
        """
        if isinstance(data, list):
            data = bytes(data)

        crc = self.calculate(data)
        return data + crc


def main():
    """命令行主函数"""
    parser = argparse.ArgumentParser(description='CRC16-Modbus校验工具')
    parser.add_argument('-d', '--data', type=str, help='输入数据 (十六进制, 空格分隔)')
    parser.add_argument('-f', '--file', type=str, help='从文件读取数据')
    parser.add_argument('-v', '--verify', action='store_true', help='验证数据CRC是否正确')
    parser.add_argument('-a', '--add', action='store_true', help='为数据添加CRC')
    parser.add_argument('--interactive', action='store_true', help='交互模式')

    args = parser.parse_args()

    crc = CRC16Modbus()

    # 交互模式
    if args.interactive:
        print("=== CRC16-Modbus 校验工具 (交互模式) ===")
        print("输入 'help' 查看帮助, 'quit' 退出")

        while True:
            try:
                user_input = input("\n> ").strip().lower()

                if user_input == 'quit' or user_input == 'q':
                    break
                elif user_input == 'help':
                    print("""
可用命令:
  calc <hex_data>     - 计算CRC校验码
  verify <hex_data>   - 验证CRC校验码
  add <hex_data>      - 添加CRC校验码
  help               - 显示帮助
  quit               - 退出程序

示例:
  calc 01 03 00 10 00 02      # 计算CRC
  verify 01 03 00 10 00 02 C5 F1  # 验证CRC
  add 01 03 00 10 00 02        # 添加CRC
                    """)
                elif user_input.startswith('calc '):
                    hex_str = user_input[5:].strip()
                    data = bytes.fromhex(hex_str.replace(' ', ''))
                    crc_result = crc.calculate(data)
                    print(f"CRC校验码: {crc_result.hex().upper()}")
                    print(f"十六进制: {' '.join(f'{b:02X}' for b in crc_result)}")
                elif user_input.startswith('verify '):
                    hex_str = user_input[7:].strip()
                    data = bytes.fromhex(hex_str.replace(' ', ''))
                    if crc.verify(data):
                        print("✅ CRC校验通过")
                    else:
                        print("❌ CRC校验失败")
                elif user_input.startswith('add '):
                    hex_str = user_input[4:].strip()
                    data = bytes.fromhex(hex_str.replace(' ', ''))
                    data_with_crc = crc.add_crc(data)
                    print(f"完整数据: {data_with_crc.hex().upper()}")
                    print(f"十六进制: {' '.join(f'{b:02X}' for b in data_with_crc)}")
                else:
                    print("未知命令。输入 'help' 查看帮助。")

            except KeyboardInterrupt:
                print("\n程序已退出")
                break
            except Exception as e:
                print(f"错误: {e}")

        return

    # 从文件读取
    if args.file:
        try:
            with open(args.file, 'rb') as f:
                data = f.read()
        except Exception as e:
            print(f"读取文件失败: {e}")
            return
    # 从命令行读取
    elif args.data:
        try:
            # 移除空格和分隔符
            hex_str = args.data.replace(' ', '').replace('0x', '').replace(',', ' ')
            data = bytes.fromhex(hex_str)
        except Exception as e:
            print(f"十六进制数据解析失败: {e}")
            return
    else:
        # 演示模式
        print("=== CRC16-Modbus 校验工具演示 ===")

        # 示例数据
        demo_data = bytes([0x01, 0x03, 0x00, 0x10, 0x00, 0x02])
        print(f"示例数据: {' '.join(f'{b:02X}' for b in demo_data)}")

        # 计算CRC
        crc_result = crc.calculate(demo_data)
        print(f"CRC校验码: {' '.join(f'{b:02X}' for b in crc_result)}")

        # 添加CRC
        data_with_crc = crc.add_crc(demo_data)
        print(f"完整数据: {' '.join(f'{b:02X}' for b in data_with_crc)}")

        # 验证CRC
        if crc.verify(data_with_crc):
            print("✅ CRC校验通过")
        else:
            print("❌ CRC校验失败")

        # 使用说明
        print("\n使用方法:")
        print("  python crc16_modbus.py -d '01 03 00 10 00 02'        # 计算CRC")
        print("  python crc16_modbus.py -d '01 03 00 10 00 02' -v    # 验证CRC")
        print("  python crc16_modbus.py -d '01 03 00 10 00 02' -a    # 添加CRC")
        print("  python crc16_modbus.py --interactive                 # 交互模式")
        return

    # 执行相应操作
    if args.verify:
        if crc.verify(data):
            print("✅ CRC校验通过")
        else:
            print("❌ CRC校验失败")
    elif args.add:
        data_with_crc = crc.add_crc(data)
        print(f"原始数据: {' '.join(f'{b:02X}' for b in data)}")
        print(f"CRC校验码: {' '.join(f'{b:02X}' for b in data_with_crc[-2:])}")
        print(f"完整数据: {' '.join(f'{b:02X}' for b in data_with_crc)}")
    else:
        crc_result = crc.calculate(data)
        print(f"数据: {' '.join(f'{b:02X}' for b in data)}")
        print(f"CRC校验码: {' '.join(f'{b:02X}' for b in crc_result)}")


if __name__ == '__main__':
    main()