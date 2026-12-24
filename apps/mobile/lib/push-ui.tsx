import { Linking, View } from "react-native";
import { useAct, useApp } from "./app";
import { usePush } from "./push";
import { useTheme } from "./theme";
import { Act, Badge, Btn, Check, H2, Note, P } from "./ui";

/** Asked once on Home, in our own words, before the phone asks. A phone lets an app ask only once or twice. */
export function PushBar() {
  const { s } = useTheme(), { allowed, choice, ready, turnOn, later } = usePush();
  if (!ready || choice || allowed === "none" || allowed === "no") return null;
  return <Note title="Know about new opportunities first"><P>Get a short notification on this phone when something fits you, a closing date is near or someone writes to you.</P><View style={[s.row, { marginTop: 8 }]}><Act small kind="main" done="Notifications are on." run={turnOn}>Turn on</Act><Act small run={later}>Not now</Act></View></Note>;
}
export function PushSettings() {
  const { s } = useTheme(), { say } = useApp(), { act } = useAct(), { allowed, choice, ready, device, turnOn, turnOff, setQuiet, test } = usePush();
  if (!ready || allowed === "none") return null;
  const on = choice === "on" && allowed === "yes";
  return <View style={{ gap: 10 }}><H2>On this phone</H2>
    {allowed === "no" ? <><P>Notifications from Afrivexis are blocked in the settings of your phone.</P><Btn kind="main" onPress={() => void Linking.openSettings()}>Open the phone’s settings</Btn></>
      : !on ? <><P>Get a short notification when something fits you, a closing date is near or someone writes to you. You choose what about.</P><Act kind="main" done="Notifications are on." run={turnOn}>Turn on notifications</Act></>
      : <><Badge tone="good">Notifications are on</Badge>{device && <Check on={device.quiet} onChange={(v) => void act(() => setQuiet(v))}>Quiet at night, from 9 in the evening to 7 in the morning. Security messages still come.</Check>}
        <View style={s.row}>{device && <Act small run={async () => say(await test())}>Send me a test</Act>}<Act small kind="bad" done="No more notifications on this phone." run={turnOff}>Turn off</Act></View>{!device && <P soft>We could not reach Afrivexis just now, so changes have to wait.</P>}</>}
  </View>;
}
