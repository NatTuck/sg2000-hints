The claim you want to make sits at the intersection of **security threat modeling, property law, and the free-software critique of “trusted computing.”** It is a normative position rather than a mainstream technical consensus, but it is well represented in the literature—often under labels like **threat-model inversion**, **tivoization**, **owner-controlled computing**, and the **“user as adversary” critique**. Below are the strongest references, grouped by the argument they support.

---

## 1. The core reframing: “the user is the adversary”

The most direct statement of your point comes from a 2026 LWN comment on firmware updates:

> “On modern hardware it’s like the **user is the threat in the threat model**… When my AMD CPU has a vuln that allows a local attacker to load unsigned microcode, I want it patched on my servers, and I absolutely want it **unpatched on my home devices**, because maybe I will get to be the threat in the threat model and run my own code on the CPU I bought.”

This is exactly the inversion you are describing: the vendor’s security model treats the owner as a potential attacker, and the “fix” removes the owner’s ability to use their own hardware. The commenter also notes they do not trust vendor firmware “to do things that are in my best interest” and that attestation increasingly “get[s] in the way” of running code at all.

---

## 2. Tivoization: “Whom does it protect, and from whom?”

The GNU Project’s critique of **tivoization** is the canonical free-software statement of your argument. The hardware refuses to run modified firmware unless it is signed by the manufacturer, and the manufacturer markets this as a security feature. GNU asks the question directly:

> “The publisher or the manufacturer may advertize this forced signature check as a ‘feature.’ Here is their argument: your computer won’t boot (or will lack important features) if the hardware detects corrupted firmware, so tivoization protects you and your data. But we should wonder: **whom does it protect, and from whom? Who is the owner of this lock?** Who decides what is good or bad software for our own computing? If it is not us, then **this computer is not loyal**.”

And the conclusion is blunt:

> “Preventing unsigned or self-signed versions of the firmware to be run is a way for the manufacturer and publisher to keep the control over your computing… It **only serves the purpose of the publisher or manufacturer, and has no benefit to the software user or the hardware owner**.”

This is as close as the literature comes to your exact framing: the security feature serves the vendor’s interests against the owner, not the owner’s interests against an external attacker.

---

## 3. “Loyal computing”: the computer must obey its owner

Richard Stallman’s **“loyal computers”** essay defines the normative baseline your argument presupposes:

> “We say that running free software on your computer means that its operation is under your control. Implicitly this presupposes that your computer will do what your programs tell it to do, and no more. In other words, that **your computer will be loyal to you**.”

A “loyal” computer is **neutral toward software**: it runs whatever the owner installs, without prejudice. Any feature that prevents the owner from running their chosen software violates that neutrality. Stallman’s framework gives you the philosophical vocabulary: a vendor-imposed restriction is not a “security feature” in the owner’s threat model; it is **disloyalty**—the machine is obeying someone else.

---

## 4. Property and “The End of Ownership”

Legal scholarship on digital property directly supports the claim that vendors use “security” to retain control over things users believe they own.

Aaron Perzanowski and Jason Schultz’s book **The End of Ownership: Personal Property in the Digital Economy** (MIT Press, 2016) argues that in the digital marketplace, vendors use technology and contract terms to shift what looks like a sale into a **license**, stripping owners of the rights that ordinarily accompany property. The right-to-repair literature extends this to hardware:

> “Manufacturers claim that repair restrictions ensure consumer safety… critics argue that these justifications serve to entrench corporate monopolies and extend product control **beyond the point of sale**… At stake are fundamental questions about technological citizenship and democratic rights.”

A systematic review of the right-to-repair field notes that restrictive practices reflect “social unease with repair systems that allow original equipment manufacturers (OEMs) to **tighten their grip on their products and lock customers into manufacturer control**.”

This is the legal-property version of your point: the vendor treats the device as still belonging to the vendor after sale, and “security” is the mechanism of retention.

---

## 5. “Cybersecurity” as a pretext for control

The Stanford Cyberlaw blog (with Dr. Avi Rubin of Johns Hopkins) directly challenges the claim that vendor lock-in is about security:

> “Vendors often claim that proprietary lock-in (or access) to devices and restricting internal product information about them from public view is necessary to protect users from ‘cybersecurity concerns.’ **We strongly disagree with that reasoning, finding it both disingenuous and false**.”

They argue that the real driver is the creation of a **digital “company town”** where the vendor, and only the vendor, controls access, service, and functionality. This is useful because it moves the debate from “is the vendor’s security model technically justified?” to “**whose interests does the security model serve?**”—which is precisely your point.

---

## 6. DRM and “you are the invader”

The Free Software Foundation Europe’s definition of **Digital Restrictions Management (DRM)** is another direct articulation:

> “DRM refers to technology which **inhibits a particular use of digital media where that use is not desired or intended by the hardware manufacturer**, publisher or copyright holder… Free Software is software that puts the user in control of their own computers and devices.”

A more pointed formulation from the same tradition: “In fact, **for DRM, you are the invader**.” The device is designed around the assumption that the owner is the threat.

---

## 7. Owner-controlled computing as the alternative threat model

The **“Owner-Controlled Computers”** literature defines the normative alternative explicitly:

> “An **owner-controlled boot process** is one in which all mutable software executed by processors of privilege equal to or higher than the CPU is under the control of the computer’s owner, **and not of some other party (e.g. the manufacturer)**.”

From this perspective, a vendor-controlled root of trust is not a neutral security primitive; it is a **transfer of control away from the owner**. Matthew Garrett’s analysis of Intel Boot Guard makes the same point technically: the system vendor holds the signing key and can make it impossible for end-users to install replacement firmware such as Coreboot.

---

## How to frame this in the deck without overclaiming

(This is bullshit. This class of infringement on basic property rights is either fraud, conversion,
or similar. We can't even *get to* asserting the existence of a contract between
a consumer and a manufacturer because the manufacturer probably wasn't a party
to the sale.)

You can present this as a **normative critique of threat-model inversion**, supported by these sources, while acknowledging that it is a contested position. A defensible formulation is:

- **Technical threat models are not politically neutral.** Choosing “the user” as an adversary is a design decision that distributes power toward the vendor.
- **The literature has a name for this**: tivoization, DRM, owner-controlled computing, the “user as adversary” critique.
- **The strongest version of the claim** is not “any restriction is an attack,” but: **a security feature that treats the legitimate owner as the threat, and that the owner cannot override or audit, converts the vendor into an adversary in the owner’s threat model**—because the vendor now has the technical capability to prevent the owner from using their own property.

That framing keeps the argument rigorous while still making the point you want to make.
