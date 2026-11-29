// Workaround for HIP device code with GCC 14+ libstdc++ and Clang < 21 (ROCm 6.4: Clang 19).
//
// libstdc++ checks bounds in constexpr functions such as std::span::operator[] by calling
// std::__glibcxx_assert_fail(), a host-only function. Clang treats constexpr functions as
// __host__ __device__, so using them in a kernel fails with
//   "reference to __host__ function '__glibcxx_assert_fail' in __host__ __device__ function".
//
// This file is found before libstdc++'s own bits/c++config.h through -I in CMAKE_HIP_FLAGS
// (preset mxs-lumi-g in CMakeUserPresets.json). It includes the real file and adds a device
// version of the function. Clang 21 ships the same wrapper; with Clang >= 21 this file is not needed.

#ifndef WALBERLA_MXS_HIP_CPP_CONFIG_WRAPPER
#define WALBERLA_MXS_HIP_CPP_CONFIG_WRAPPER

#include_next <bits/c++config.h>

#if defined(__HIP__) && defined(__GLIBCXX__)
namespace std {
#ifdef _GLIBCXX_BEGIN_NAMESPACE_VERSION
_GLIBCXX_BEGIN_NAMESPACE_VERSION
#endif

// only reached inside a constant evaluation, so it never runs; if it ever did, the kernel traps
__attribute__((device, noreturn, always_inline)) inline void __glibcxx_assert_fail(...) noexcept
{
   __builtin_trap();
}

#ifdef _GLIBCXX_BEGIN_NAMESPACE_VERSION
_GLIBCXX_END_NAMESPACE_VERSION
#endif
} // namespace std
#endif

#endif
