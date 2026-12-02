Scriptname Awww Hidden
{Compile stub only, never shipped: Awwww - Interactive Touch 2.2.1 ships the real Awww.pex. Signatures from its "API for
mod authors".}
Function Begin(ObjectReference akTarget) global native
bool Function Refuse(Actor akActor, string asWhat = "", string asReason = "", float afSeconds = 0.0) global native
bool Function Allow(Actor akActor, string asWhat = "") global native
bool Function Interrupt(Actor akActor, string asReason = "", bool abEndScene = false) global native
