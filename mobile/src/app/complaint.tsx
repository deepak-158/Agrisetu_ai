import { router } from 'expo-router';
import { useState } from 'react';

import { Button, Card, ErrorBox, Field, Muted, Note, Screen } from '@/components/ui';
import { api } from '@/lib/api';

export default function Complaint() {
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const send = async () => {
    setError(null);
    try { await api('/api/complaints', { body: { subject, body } }); setDone(true); } catch (e: any) { setError(e.message); }
  };
  return (
    <Screen>
      <Card>
        <Muted>Tell the AgriSetu team about wrong listings, disputes or app problems. An admin will review it.</Muted>
        <Field label="Subject" value={subject} onChangeText={setSubject} />
        <Field label="Details" value={body} onChangeText={setBody} multiline style={{ minHeight: 100, textAlignVertical: 'top' }} />
        <ErrorBox error={error} />
        {done ? <Note tone="green">Sent. You will get a notification when it is resolved.</Note> : <Button title="Send" onPress={send} />}
        {done && <Button title="Back" variant="ghost" onPress={() => router.back()} />}
      </Card>
    </Screen>
  );
}
