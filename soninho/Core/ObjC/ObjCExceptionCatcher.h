//
//  ObjCExceptionCatcher.h
//  soninho
//
//  Swift cannot catch Objective-C exceptions; AVAudioEngine reports some
//  failures (installTap format mismatch) by raising one, which kills the app.
//  This turns such an exception into an NSError for the few calls that need it.
//

#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN

// MARK: - ObjC Exception Catcher
@interface ObjCExceptionCatcher : NSObject

/// Runs `block`; returns NO and fills `error` if it raised an NSException.
+ (BOOL)tryBlock:(NS_NOESCAPE void (^)(void))block error:(NSError * _Nullable * _Nullable)error NS_SWIFT_NAME(perform(_:));

@end

NS_ASSUME_NONNULL_END
