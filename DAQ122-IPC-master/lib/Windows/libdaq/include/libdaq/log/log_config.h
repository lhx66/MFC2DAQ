#pragma once

// clang-format off
#define SPDLOG_ACTIVE_LEVEL SPDLOG_LOGGER_TRACE
#define FMT_HEADER_ONLY
#include <spdlog/fmt/fmt.h>
#include <spdlog/spdlog.h>
#include <spdlog/sinks/stdout_sinks.h>
// clang-format on

namespace lockzhiner {
#define DAQ_LIB_SPD_LOGGER_NAME "libdaq"
#define DAQ_LIB_LOGGER_INFO(devcie_name, ...)               \
  {                                                         \
    auto get_logger = spdlog::get(devcie_name);             \
    SPDLOG_LOGGER_INFO(get_logger, __VA_ARGS__);            \
  }
#define DAQ_LIB_LOGGER_DEBUG(devcie_name, ...)              \
  {                                                         \
    auto get_logger = spdlog::get(devcie_name);             \
    SPDLOG_LOGGER_DEBUG(get_logger, __VA_ARGS__);           \
  }
#define DAQ_LIB_LOGGER_WARN(devcie_name, ...)               \
  {                                                         \
    auto get_logger = spdlog::get(devcie_name);             \
    SPDLOG_LOGGER_WARN(get_logger, __VA_ARGS__);            \
  }
#define DAQ_LIB_LOGGER_ERROR(devcie_name, ...)              \
  {                                                         \
    auto get_logger = spdlog::get(devcie_name);             \
    SPDLOG_LOGGER_ERROR(get_logger, __VA_ARGS__);           \
  }
#define DAQ_LIB_LOGGER_CRITICAL(devcie_name, ...)           \
  {                                                         \
    auto get_logger = spdlog::get(devcie_name_);            \
    SPDLOG_LOGGER_CRITICAL(get_logger, __VA_ARGS__);        \
  }

}  // namespace lockzhiner
