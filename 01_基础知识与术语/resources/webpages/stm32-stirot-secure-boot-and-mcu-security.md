# STMicroelectronics — STiRoT Secure Boot and MCU Security

- Publisher: STMicroelectronics
- AN6007 Rev.9: June 2026
- AN5156 current page revision: June 2026 (Rev.14 page)
- Official pages: https://www.st.com/content/st_com/en/technical-documents/an6007-getting-started-with-stirot-st-immutable-root-of-trust-for-stm32h5-mcus-stmicroelectronics.html ; https://www.st.com/content/st_com/en/technical-documents/an5156-introduction-to-security-for-stm32-mcus-stmicroelectronics.html
- Accessed: 2026-12-05
- Source ID: SRC-01-0344

## Verified points

AN6007 describes STiRoT as an immutable first boot stage for applicable STM32H5 devices. It provides secure boot verification of application authenticity/integrity and secure firmware update verification/installation. AN5156 describes MCU security mechanisms and a chain of trust in which each component is guaranteed by a preceding trusted component. The STM32H5 documentation page also lists separate debug-authentication and secure-install application notes.

## Servo-system application

This is a vendor-specific implementation example for the listed STM32 parts and revisions. Do not assume identical Root of Trust, TrustZone, debug-lock, OTP/eFuse, or secure-update behavior across all MCU families. Consult the exact part number's reference manual, security guidance, errata, lifecycle state, and certification scope.

This file is an original research summary, not a copy of vendor documentation.