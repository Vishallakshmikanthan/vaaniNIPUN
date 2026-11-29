const { execSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");

const mobileDir = path.resolve(__dirname, "..");
const androidDir = path.join(mobileDir, "android");
const releaseDir = path.join(mobileDir, "release");

const jdkCandidates = [
  process.env.JAVA_HOME,
  "C:\\Program Files\\Eclipse Adoptium\\jdk-21.0.12.101-hotspot",
  "C:\\Program Files\\Eclipse Adoptium\\jdk-17.0.20.101-hotspot",
].filter(Boolean);
const javaHome = jdkCandidates.find((p) => fs.existsSync(p));
const androidHome =
  process.env.ANDROID_HOME ||
  process.env.ANDROID_SDK_ROOT ||
  path.join(process.env.LOCALAPPDATA || "", "Android", "Sdk");

const env = {
  ...process.env,
  ...(javaHome ? { JAVA_HOME: javaHome } : {}),
  ...(androidHome && fs.existsSync(androidHome)
    ? { ANDROID_HOME: androidHome, ANDROID_SDK_ROOT: androidHome }
    : {}),
};

console.log("[mobile] Syncing Capacitor web bundle into Android project...");
execSync("npx cap sync android", { cwd: mobileDir, stdio: "inherit", env });

console.log("[mobile] Building Android APK via Gradle...");
if (process.platform !== "win32") {
  fs.chmodSync(path.join(androidDir, "gradlew"), 0o755);
}
const gradleFlags = process.env.CI ? " --no-daemon --stacktrace" : "";
const gradleCmd =
  process.platform === "win32"
    ? `gradlew.bat assembleDebug${gradleFlags}`
    : `./gradlew assembleDebug${gradleFlags}`;
execSync(gradleCmd, { cwd: androidDir, stdio: "inherit", env });

const builtApk = path.join(androidDir, "app", "build", "outputs", "apk", "debug", "app-debug.apk");
fs.mkdirSync(releaseDir, { recursive: true });
const outApk = path.join(releaseDir, "VaaniNIPUN-v2.0.apk");
fs.copyFileSync(builtApk, outApk);
console.log(`[mobile] Android APK ready -> ${outApk}`);
