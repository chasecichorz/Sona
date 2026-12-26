// What the installer's window shows while Sona is installed. What it is
// doing is said aloud (sona-install-speech.py).
import QtQuick 2.0;
import calamares.slideshow 1.0;

Presentation {
    id: presentation

    Slide {
        Text {
            anchors.centerIn: parent
            text: "Sona is being installed. Its progress is said as it goes."
            wrapMode: Text.WordWrap
            width: parent.width * 0.8
            horizontalAlignment: Text.AlignHCenter
            font.pixelSize: 22
        }
    }

    function onActivate() {}
    function onLeave() {}
}
