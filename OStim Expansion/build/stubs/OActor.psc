Scriptname OActor
{Compile stub: the OStim Standalone natives MRB_OStimLive needs. Signature copied from OStim's OActor.psc.}

bool Function IsInOStim(Actor Act) Global Native

float Function GetExcitement(Actor Act) Global Native

int Function GetThreadID(Actor Act) Global Native

bool Function VerifyActors(Actor[] Actors) Global Native

Function ModifyExcitement(Actor Act, float Excitement, bool RespectMultiplier = false) Global Native
