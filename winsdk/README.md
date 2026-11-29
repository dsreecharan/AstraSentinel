# MK-IV-D — DJI Windows SDK feasibility checkpoint

**Checkpoint date:** 2026-11-29  
**Application:** DJIWindowsSDKSample, x86 UWP, package identity `com.wsdk.sample`, local package version `1.0.3.0`.  
**Scope:** independent Windows SDK laboratory application; no modification of the AstraSentinel Python pipeline.

## Evidence and limitations

The developer reported the following from the Windows workstation:
- Official DJI Windows SDK checkout at `f89ed8c`.
- Visual Studio Community 2026 18.12.1, MSBuild 18.12.3, MSVC 14.52 (v145), Windows SDK 10.0.26100.0.
- Native DJIVideoParser DLL and x86 UWP executable compiled; unsigned APPX generated.
- Legacy ANGLE.WindowsStore 2.1.13 restored with packages.config restore enabled.
- Microsoft.NETCore.UniversalWindowsPlatform updated from 6.0.4 to 6.2.14; explicit direct/transitive NuGet audit completed without reported vulnerability warnings.
- Local development certificate created, APPX signed and verified with zero signature warnings/errors, and original sample installed and launched. Initial online DJI registration succeeded.
- Automatic registration and navigation-cache fix iterated through versions 1.0.1.0–1.0.3.0. The 1.0.3.0 rebuild and signature verification succeeded. The initial update installation was blocked by an in-use application (0x80073D02); the developer subsequently reported the corrected version worked perfectly after the deployment instructions.

This checkpoint reconstructs the final source changes from the conversation and build logs. It is **not a byte-for-byte capture of the workstation checkout**. No Windows build or runtime test was performed by the GitHub publishing process. Compiler warnings and legacy proprietary dependencies remain; a clean NuGet audit is not a comprehensive security assessment.

Aircraft connection, live native video and live instruments have not been independently verified in the supplied evidence. DJI documents the original Mavic Air as Wi-Fi-only for Windows SDK connectivity; the physical remote-controller workflow is not supported by that direct connection mode. Do not switch aircraft modes or use flight-control functions for this checkpoint. Keep controller-based DJI GO 4 and the Android SDK lab as separate paths.

Official sources:
- [DJI Windows SDK upstream](https://github.com/dji-sdk/Windows-SDK/tree/f89ed8c628d172aef756ec6d5d790d2b7a6e2e0a)
- [Mavic Air connection guide](https://developer.dji.com/windows-sdk/documentation/connection/MavicAir.html)
- [NuGet vulnerability advisory](https://github.com/advisories/GHSA-jc8g-xhw5-6x46)

## Files and credential boundaries

`ActivatingPage.xaml.cs.template` captures the automatic activation change, page caching, manual retry and corrected key validation. The placeholder is intentional. No DJI App Key, certificate, private key, vendor binaries, APPX packages, raw logs, or aircraft data are included. Do not commit the locally populated activation file or distribute a package containing an embedded key. An embedded application key can be extracted; use a locally provisioned or appropriately protected configuration for subsequent development. Rotate previously exposed credentials if the provider permits.

## Reproduce in a separate, private checkout

These commands are for **a fresh checkout**, not for replacing the existing working installation. Obtain the vendor SDK directly from DJI; do not copy its binaries into AstraSentinel. Open a Visual Studio Developer Command Prompt for x86 target / x64 host.

```cmd
git clone https://github.com/dji-sdk/Windows-SDK.git D:\AstraSentinel-WinSDK-Repro
cd /d D:\AstraSentinel-WinSDK-Repro
git checkout --detach f89ed8c628d172aef756ec6d5d790d2b7a6e2e0a
git switch -c local-winsdk-lab
cd "Sample Code"
```

Apply these three local source changes:
1. In `DJIWindowsSDKSample_x86\DJIWindowsSDKSample_x86.csproj`, change the `Microsoft.NETCore.UniversalWindowsPlatform` PackageReference Version from 6.0.4 to 6.2.14.
2. In `DJIWindowsSDKSample_x86\Package.appxmanifest`, set the Identity Version to 1.0.3.0. Preserve `Name="com.wsdk.sample"` and `Publisher="CN=DJI"` for this local reproduction.
3. Copy `ActivatingPage.xaml.cs.template` from this checkpoint into `DJISampleSources\DJISDKInitializing\ActivatingPage.xaml.cs`. In that external checkout, populate only the AppKey constant with a valid Windows SDK key registered for the package name. Never push the populated file. Leave the regex validation intact; comparing the submitted key to the actual embedded key caused a local rejection in the earlier version.

The activation page requests registration once when first opened, retains its instance across menu navigation, and displays the actual registration callback. This does not bypass registration or guarantee offline operation.

## Restore and compile

Initialize the installed VS environment if necessary:
```cmd
call "C:\Program Files\Microsoft Visual Studio\18\Community\Common7\Tools\VsDevCmd.bat" -arch=x86 -host_arch=x64
```

From the upstream `Sample Code` directory:
```cmd
msbuild "DJIWindowsSDKSample_x86\DJIWindowsSDKSample_x86.csproj" /t:Restore /p:RestorePackagesConfig=true /p:Configuration=Debug /p:Platform=x86 /p:PlatformToolset=v145 /p:WindowsTargetPlatformVersion=10.0.26100.0 /p:TargetPlatformVersion=10.0.26100.0 /p:NuGetAudit=true /p:NuGetAuditMode=all /p:RestoreForce=true /p:SolutionDir="%CD%\\" /v:minimal
msbuild "DJIWindowsSDKSample_x86\DJIWindowsSDKSample_x86.csproj" /t:Build /p:Configuration=Debug /p:Platform=x86 /p:PlatformToolset=v145 /p:WindowsTargetPlatformVersion=10.0.26100.0 /p:TargetPlatformVersion=10.0.26100.0 /p:AppxPackageSigningEnabled=false /p:AppxBundle=Never /p:SolutionDir="%CD%\\" /m /v:minimal
```

Build the x86 project directly, not the full solution (which attempted to build the x64 project against x86 settings). Verify the legacy targets file `packages\ANGLE.WindowsStore.2.1.13\build\native\ANGLE.WindowsStore.targets` exists. If project-only restore misses it, run the solution restore with the same restore properties and /p:RestorePackagesConfig=true, then re-run the x86 project restore and audit. The original x64 project was not upgraded in the tested workflow.

Unsigned artifacts are for compilation verification only. Expected package:
```text
DJIWindowsSDKSample_x86\AppPackages\DJIWindowsSDKSample_x86_1.0.3.0_x86_Debug_Test\DJIWindowsSDKSample_x86_1.0.3.0_x86_Debug.appx
```

## Local signing and deployment

Use the existing local development signing certificate, or generate a dedicated code-signing certificate matching the manifest publisher according to [Microsoft's development signing guidance](https://learn.microsoft.com/windows/msix/package/create-certificate-package-signing). The locally created CN=DJI certificate is self-signed, not issued by DJI. Trust only that specific certificate in TrustedPeople on the test machine; do not disable verification or trust it as a root. Never export the private key or commit certificate files.

```cmd
set "APPX_PATH=%CD%\DJIWindowsSDKSample_x86\AppPackages\DJIWindowsSDKSample_x86_1.0.3.0_x86_Debug_Test\DJIWindowsSDKSample_x86_1.0.3.0_x86_Debug.appx"
signtool sign /fd SHA256 /sha1 YOUR_LOCAL_CERTIFICATE_THUMBPRINT "%APPX_PATH%"
signtool verify /pa /v "%APPX_PATH%"
```

Close the existing sample with the aircraft disconnected before deploying. Only if signature verification succeeds:
```cmd
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $d=Get-ChildItem (Join-Path (Split-Path $env:APPX_PATH) 'Dependencies\x86') -Filter '*.appx'; Add-AppxPackage -Path $env:APPX_PATH -DependencyPath $d.FullName"
powershell -NoProfile -Command "Get-AppxPackage -Name 'com.wsdk.sample' | Where-Object {$_.InstallLocation} | Format-List Name,Version,Architecture,Status"
```

Launch from Start, open Activation with internet access, observe the real SDK response and test menu navigation. A version equal to or below an already installed version may require separate update handling; do not uninstall the working copy merely to reproduce this checkpoint. This is a local feasibility sample, not a production-ready application.

## Next work

Preserve the physical remote controller. Evaluate read-only aircraft instrument availability through the separately registered Android Mobile SDK, and investigate supported GO 4 data export options. Keep the existing RTMP pipeline unchanged. No real-world target positioning or identity-tracking feature is introduced by this checkpoint.
